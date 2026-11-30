from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from io import BytesIO
from itertools import groupby
from pathlib import PurePosixPath
from uuid import UUID, uuid5

import tiktoken
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter
from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.modules.knowledge.artifacts.manifest import ArtifactRecord
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore
from src.modules.knowledge.classification import classify_content
from src.modules.knowledge.ingestion.chunking.registry import ChunkingPlan
from src.modules.knowledge.ingestion.chunking.tables import (
    html_question_answer_rows,
    html_row_fragments,
)
from src.modules.knowledge.ingestion.stages.coverage import (
    CoverageLedger,
    coverage_json,
)
from src.modules.knowledge.ingestion.stages.normalize import (
    AssetReference,
    NormalizedBlock,
    TextFormat,
    is_empty_source_text,
)
from src.modules.knowledge.retrieval.contracts import SourceLocation
from src.modules.knowledge.retrieval.profile import TEXT_PAYLOAD_BYTE_CAP, text_payload_nfd_bytes

_MARKDOWN_HEADERS = [("#" * level, f"Header {level}") for level in range(1, 7)]
_ATOMIC_TYPES = {
    "aside",
    "caption",
    "chart",
    "code",
    "equation",
    "footer",
    "footnote",
    "formula",
    "header",
    "image",
    "list",
    "page_number",
    "page_footnote",
    "algorithm",
    "index",
    "reference",
    "table",
}
_VISUAL_TYPES = {"chart", "equation", "formula", "image", "table"}


class ChunkingError(RuntimeError):
    pass


class KnowledgeChunk(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    chunk_id: UUID
    block_ids: tuple[UUID, ...]
    ordinal: int = Field(ge=0)
    previous_chunk_id: UUID | None = None
    next_chunk_id: UUID | None = None
    section_path: tuple[str, ...] = ()
    page_range: tuple[int, int] | None = None
    bbox_list: tuple[tuple[float, float, float, float], ...] = ()
    source_locations: tuple[SourceLocation, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )
    content: str
    text_format: TextFormat
    token_count: int = Field(ge=0)
    asset_refs: tuple[AssetReference, ...] = Field(default=(), exclude_if=lambda value: not value)

    @model_validator(mode="after")
    def require_content_or_media(self) -> KnowledgeChunk:
        if not self.content.strip() and not self.asset_refs:
            raise ValueError("chunk requires source text or media")
        return self


@dataclass(frozen=True, slots=True)
class _Piece:
    content: str
    blocks: tuple[NormalizedBlock, ...]
    section_path: tuple[str, ...]
    text_format: TextFormat
    sealed: bool = False


class KnowledgeChunker:
    def __init__(
        self,
        version_id: UUID,
        *,
        chunk_size: int = 800,
        chunk_overlap: int = 120,
        encoding_name: str = "cl100k_base",
        text_payload_byte_budget: int = TEXT_PAYLOAD_BYTE_CAP,
        separators: list[str] | None = None,
        template: ChunkingPlan | None = None,
    ) -> None:
        if chunk_size < 1 or chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError("chunk token budget is invalid")
        self.version_id = version_id
        self.template = template
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        if not 1 <= text_payload_byte_budget <= TEXT_PAYLOAD_BYTE_CAP:
            raise ValueError("chunk byte budget is invalid")
        self.text_payload_byte_budget = text_payload_byte_budget
        self.encoder = tiktoken.get_encoding(encoding_name)
        self.recursive_splitter = RecursiveCharacterTextSplitter(
            length_function=self._split_length,
            strip_whitespace=False,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=(
                separators
                if separators is not None
                else ["\n\n", "\n", "。", "．", ".", "，", ",", "、", " ", ""]
            ),
        )
        self.markdown_splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=_MARKDOWN_HEADERS,
            strip_headers=False,
            return_each_line=True,
        )

    @classmethod
    def for_template(
        cls,
        version_id: UUID,
        template: ChunkingPlan,
        *,
        encoding_name: str = "cl100k_base",
        text_payload_byte_budget: int = TEXT_PAYLOAD_BYTE_CAP,
    ) -> KnowledgeChunker:
        separators = list(dict.fromkeys(template.delimiters)) + [""]
        return cls(
            version_id,
            chunk_size=template.token_budget,
            chunk_overlap=template.token_budget * template.overlap_percent // 100,
            encoding_name=encoding_name,
            text_payload_byte_budget=text_payload_byte_budget,
            separators=separators,
            template=template,
        )

    def chunk(self, blocks: tuple[NormalizedBlock, ...]) -> tuple[KnowledgeChunk, ...]:
        ordered = tuple(sorted(blocks, key=lambda item: item.reading_order))
        if self.template is not None and self.template.kind == "one":
            return self._linked_chunks(_whole_pieces((ordered,)))
        if self.template is not None and self.template.kind == "page":
            pages = (
                tuple(group)
                for _, group in groupby(
                    ordered,
                    key=lambda block: (
                        (block.page_index, None)
                        if block.page_index is not None
                        else (None, block.block_id)
                    ),
                )
            )
            return self._linked_chunks(_whole_pieces(pages))
        if self.template is not None and self.template.kind == "qa":
            return self._linked_chunks(_qa_pieces(ordered))
        if self.template is not None and self.template.kind in {"title", "manual"}:
            return self._linked_chunks(_title_pieces(ordered, self.template))
        pieces: list[_Piece] = []
        continuations: dict[UUID, list[NormalizedBlock]] = {}
        blocks_by_id = {block.block_id: block for block in blocks}
        for block in ordered:
            if block.sub_type in {
                "cross_page_table_continuation",
                "cross_page_text_continuation",
            }:
                parent_id = block.parent_block_id
                if parent_id is None:
                    raise ChunkingError("cross-page continuation has no owner")
                parent = blocks_by_id.get(parent_id)
                allowed_types = (
                    {"table"}
                    if block.sub_type == "cross_page_table_continuation"
                    else {"paragraph", "text"}
                )
                if (
                    block.type not in allowed_types
                    or parent is None
                    or parent.type not in allowed_types
                    or block.page_index is None
                    or parent.page_index is None
                    or block.page_index <= parent.page_index
                ):
                    raise ChunkingError("invalid cross-page continuation")
                if block.fragment_semantics == "local" and not (
                    parent.fragment_semantics == "aggregate" and parent.text
                ):
                    block = block.model_copy(
                        update={
                            "captions": tuple(dict.fromkeys((*parent.captions, *block.captions))),
                            "footnotes": tuple(
                                dict.fromkeys((*parent.footnotes, *block.footnotes))
                            ),
                        }
                    )
                    pieces.extend(self._block_pieces(block))
                    continue
                if parent.fragment_semantics != "aggregate" or not parent.text:
                    continue
                continuations.setdefault(parent_id, []).append(block)
                continue
            if (
                block.fragment_semantics == "aggregate"
                and block.text is None
                and not block.asset_refs
            ):
                continue
            pieces.extend(self._block_pieces(block))
        packed = self._pack_pieces(tuple(pieces))
        if continuations:
            covered = {block.block_id for piece in packed for block in piece.blocks}
            if not set(continuations) <= covered:
                raise ChunkingError("cross-page owner has no searchable chunk")
            packed = tuple(
                _Piece(
                    piece.content,
                    tuple(
                        block
                        for source in piece.blocks
                        for block in (source, *continuations.get(source.block_id, ()))
                    ),
                    piece.section_path,
                    piece.text_format,
                    piece.sealed,
                )
                for piece in packed
            )
        return self._linked_chunks(packed)

    def _linked_chunks(self, pieces: tuple[_Piece, ...]) -> tuple[KnowledgeChunk, ...]:
        drafts = tuple(self._to_chunk(piece, ordinal) for ordinal, piece in enumerate(pieces))
        return tuple(
            chunk.model_copy(
                update={
                    "previous_chunk_id": drafts[index - 1].chunk_id if index else None,
                    "next_chunk_id": (
                        drafts[index + 1].chunk_id if index + 1 < len(drafts) else None
                    ),
                }
            )
            for index, chunk in enumerate(drafts)
        )

    def _block_pieces(self, block: NormalizedBlock) -> tuple[_Piece, ...]:
        if block.type in _VISUAL_TYPES and block.type != "table":
            actual_text = "\n\n".join(
                value for value in (block.text, *block.captions, *block.footnotes) if value
            )
            if actual_text:
                block = block.model_copy(update={"text": actual_text})
        if block.text is None or not block.text.strip():
            if block.asset_refs and block.type in _VISUAL_TYPES:
                return (_Piece("", (block,), block.section_path, TextFormat.PLAIN, sealed=True),)
            if is_empty_source_text(block):
                return ()
            raise ChunkingError("normalized textual boundary has no searchable content")
        if block.type == "table":
            return self._table_pieces(block)

        text_format = block.text_format or TextFormat.PLAIN
        if block.type in _ATOMIC_TYPES:
            return self._split_piece(
                block.text, block, block.section_path, text_format, atomic=True
            )

        pieces: list[_Piece] = []
        for content, metadata in self._markdown_source_spans(block.text):
            section_path = _extend_section_path(block.section_path, metadata)
            pieces.extend(
                self._split_piece(
                    content,
                    block,
                    section_path,
                    text_format,
                    atomic=False,
                )
            )
        return tuple(pieces)

    def _markdown_source_spans(self, text: str) -> tuple[tuple[str, dict[str, object]], ...]:
        # The official splitter owns header/fence interpretation. Its normalized
        # output only locates monotone raw spans; it never supplies evidence bytes.
        # Match the official splitter's literal newline boundary. Form feeds,
        # CR and Unicode line separators are source characters inside a line.
        segments = text.split("\n")
        lines = [part + "\n" for part in segments[:-1]] + [segments[-1]]
        offsets: list[int] = []
        offset = 0
        for line in lines:
            offsets.append(offset)
            offset += len(line)
        normalized = ["".join(filter(str.isprintable, line.strip())) for line in lines]
        starts: list[tuple[int, dict[str, object]]] = []
        cursor = 0
        for document in self.markdown_splitter.split_text(text):
            targets = [line.strip() for line in document.page_content.splitlines() if line.strip()]
            first: int | None = None
            for target in targets:
                while cursor < len(lines) and not normalized[cursor]:
                    cursor += 1
                if cursor >= len(lines) or normalized[cursor] != target:
                    raise ChunkingError("Markdown metadata cannot be bound to source spans")
                if first is None:
                    first = cursor
                cursor += 1
            if first is not None and (not starts or starts[-1][1] != document.metadata):
                starts.append((offsets[first] if starts else 0, dict(document.metadata)))
        if any(normalized[cursor:]):
            raise ChunkingError("Markdown metadata omitted source content")
        if not starts:
            return ((text, {}),)
        return tuple(
            (text[start : starts[i + 1][0] if i + 1 < len(starts) else len(text)], metadata)
            for i, (start, metadata) in enumerate(starts)
        )

    def _split_piece(
        self,
        content: str,
        block: NormalizedBlock,
        section_path: tuple[str, ...],
        text_format: TextFormat,
        *,
        atomic: bool,
    ) -> tuple[_Piece, ...]:
        if not content.strip():
            return ()
        if block.type in {"formula", "equation"}:
            return (_Piece(content, (block,), section_path, text_format, sealed=True),)
        if self._fits(content):
            return (_Piece(content, (block,), section_path, text_format, sealed=atomic),)
        splits = self.split_text(content)
        return tuple(
            _Piece(value, (block,), section_path, text_format, sealed=True) for value in splits
        )

    def _table_pieces(self, block: NormalizedBlock) -> tuple[_Piece, ...]:
        assert block.text is not None
        caption = "\n".join(value for value in block.captions if value.strip())
        conditions = "\n".join(value for value in block.footnotes if value.strip())
        if (
            self.template is not None
            and self.template.kind == "table"
            and block.text_format == TextFormat.HTML
        ):
            html_rows = html_row_fragments(block.text) or (block.text,)
            return tuple(
                _Piece(
                    row + ("\n" + conditions if conditions else ""),
                    (block,),
                    block.section_path,
                    TextFormat.HTML,
                    sealed=True,
                )
                for row in html_rows
            )
        lines = block.text.splitlines()
        nonempty = [i for i, line in enumerate(lines) if line.strip()]
        header_count = (
            nonempty[1] + 1
            if len(nonempty) > 1 and _is_markdown_separator(lines[nonempty[1]])
            else nonempty[0] + 1
            if nonempty
            else len(lines)
        )
        header = lines[:header_count]
        rows = lines[header_count:]
        prefix = "\n\n".join(value for value in (caption, conditions, "\n".join(header)) if value)
        complete = block.text
        full_content = "\n\n".join(value for value in (caption, conditions, complete) if value)
        if self.template is not None and self.template.kind == "table" and rows:
            return tuple(
                _Piece(
                    prefix + "\n" + row,
                    (block,),
                    block.section_path,
                    TextFormat.MARKDOWN,
                    sealed=True,
                )
                for row in rows
                if row.strip()
            )
        if self._fits(full_content) or not rows:
            return (
                _Piece(
                    full_content, (block,), block.section_path, TextFormat.MARKDOWN, sealed=True
                ),
            )

        groups: list[tuple[str, ...]] = []
        current: list[str] = []
        for row in rows:
            candidate = "\n".join((*current, row))
            rendered = prefix + "\n" + candidate
            if current and not self._fits(rendered):
                groups.append(tuple(current))
                current = self._overlap_rows(current, prefix)
                candidate = "\n".join((*current, row))
                rendered = prefix + "\n" + candidate
            while current and not self._fits(prefix + "\n" + "\n".join((*current, row))):
                current.pop(0)
            if not self._fits(prefix + "\n" + row):
                # A row and its complete header are one indivisible evidence unit.
                # Provider/index owners report actual hard-limit gaps without truncation.
                groups.append((row,))
                current = []
                continue
            current.append(row)
        if current:
            groups.append(tuple(current))
        return tuple(
            _Piece(
                prefix + "\n" + "\n".join(group),
                (block,),
                block.section_path,
                TextFormat.MARKDOWN,
                sealed=True,
            )
            for group in groups
        )

    def _overlap_rows(self, rows: list[str], prefix: str) -> list[str]:
        overlap: list[str] = []
        for row in reversed(rows):
            candidate = [row, *overlap]
            if self._count("\n".join(candidate)) > self.chunk_overlap:
                break
            if not self._fits(prefix + "\n" + "\n".join(candidate)):
                break
            overlap = candidate
        return overlap

    def _pack_pieces(self, pieces: tuple[_Piece, ...]) -> tuple[_Piece, ...]:
        output: list[_Piece] = []
        current: list[_Piece] = []

        def flush() -> None:
            if current:
                output.append(_combine(current))
                current.clear()

        for piece in pieces:
            if piece.sealed:
                flush()
                output.append(piece)
                continue
            if current and not _compatible(current[-1], piece):
                flush()
            candidate = _combine([*current, piece])
            if current and not self._fits(candidate.content):
                previous = list(current)
                flush()
                for overlap_piece in reversed(previous):
                    seeded = [overlap_piece, *current]
                    if self._count(_combine(seeded).content) > self.chunk_overlap:
                        break
                    current.insert(0, overlap_piece)
                if current and not _compatible(current[-1], piece):
                    flush()
                while current and not self._fits(_combine([*current, piece]).content):
                    current.pop(0)
            current.append(piece)
            if not self._fits(_combine(current).content):
                raise ChunkingError("packed chunk exceeds the text input ceiling")
        flush()
        return tuple(output)

    def _to_chunk(self, piece: _Piece, ordinal: int) -> KnowledgeChunk:
        block_ids = tuple(dict.fromkeys(block.block_id for block in piece.blocks))
        pages = [block.page_index for block in piece.blocks if block.page_index is not None]
        bboxes = tuple(
            dict.fromkeys(block.bbox for block in piece.blocks if block.bbox is not None)
        )
        identity = json.dumps(
            {
                "block_ids": [str(value) for value in block_ids],
                "content_sha256": hashlib.sha256(piece.content.encode()).hexdigest(),
                "ordinal": ordinal,
                "section_path": piece.section_path,
                "text_format": piece.text_format.value,
            },
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )
        return KnowledgeChunk(
            chunk_id=uuid5(self.version_id, identity),
            block_ids=block_ids,
            ordinal=ordinal,
            section_path=piece.section_path,
            page_range=(min(pages), max(pages)) if pages else None,
            bbox_list=bboxes,
            content=piece.content,
            text_format=piece.text_format,
            token_count=self._count(piece.content),
            asset_refs=tuple(
                dict.fromkeys(asset for block in piece.blocks for asset in block.asset_refs)
            ),
        )

    def _count(self, content: str) -> int:
        return len(self.encoder.encode_ordinary(content))

    def _fits(self, content: str) -> bool:
        return (
            self._count(content) <= self.chunk_size
            and text_payload_nfd_bytes(content) <= self.text_payload_byte_budget
        )

    def _split_length(self, content: str) -> int:
        # Dimensionless splitting measure; _count remains an actual token count.
        byte_measure = (
            text_payload_nfd_bytes(content) * self.chunk_size + self.text_payload_byte_budget - 1
        ) // self.text_payload_byte_budget
        return max(self._count(content), byte_measure)

    def split_text(self, content: str) -> tuple[str, ...]:
        """Split ordinary source text under both exact input ceilings."""
        if not content:
            return ()
        if self._fits(content):
            return (content,)
        parts = tuple(self.recursive_splitter.split_text(content))
        if not parts or any(not self._fits(part) for part in parts):
            raise ChunkingError("splitter failed to enforce the text input ceiling")
        return parts


def _compatible(left: _Piece, right: _Piece) -> bool:
    return (
        left.section_path == right.section_path
        and left.text_format == right.text_format
        and {classify_content(block.type, output_format="normalized") for block in left.blocks}
        == {classify_content(block.type, output_format="normalized") for block in right.blocks}
    )


def _combine(pieces: list[_Piece]) -> _Piece:
    if not pieces:
        raise ValueError("cannot combine an empty chunk")
    return _Piece(
        content="\n\n".join(piece.content for piece in pieces),
        blocks=tuple(block for piece in pieces for block in piece.blocks),
        section_path=pieces[0].section_path,
        text_format=pieces[0].text_format,
        sealed=True,
    )


def _extend_section_path(base: tuple[str, ...], metadata: dict[str, object]) -> tuple[str, ...]:
    result = list(base)
    for level in range(1, 7):
        value = metadata.get(f"Header {level}")
        if not isinstance(value, str) or not value.strip():
            continue
        value = value.strip()
        if result and result[-1] == value:
            continue
        result.append(value)
    return tuple(result)


def _whole_pieces(groups: Iterable[tuple[NormalizedBlock, ...]]) -> tuple[_Piece, ...]:
    result: list[_Piece] = []
    for group in groups:
        content = "\n\n".join(
            text
            for block in group
            for text in (*block.captions, block.text, *block.footnotes)
            if text and text.strip()
        )
        if content or any(block.asset_refs for block in group):
            result.append(
                _Piece(content, group, group[0].section_path, TextFormat.MARKDOWN, sealed=True)
            )
    return tuple(result)


_QUESTION = re.compile(r"^\s*(?:Question|Q|问题|问)\s*[:：]\s*(.+)$", re.IGNORECASE)
_ANSWER = re.compile(r"^\s*(?:Answer|A|回答|答)\s*[:：]\s*(.*)$", re.IGNORECASE)

_LAW_HEADINGS = (
    re.compile(r"^第[零一二三四五六七八九十百\d]+(?:分?编|部分)"),
    re.compile(r"^第[零一二三四五六七八九十百\d]+章"),
    re.compile(r"^第[零一二三四五六七八九十百\d]+节"),
    re.compile(r"^第[零一二三四五六七八九十百\d]+条"),
    re.compile(r"^[（(][零一二三四五六七八九十百\d]+[)）]"),
)
_NUMBERED_HEADING = re.compile(r"^\d{1,2}(?:\.\d{1,2}){1,4}(?=\s|$)")
_MARKDOWN_HEADING = re.compile(r"^(#{1,6})\s+\S")


def _heading_level(block: NormalizedBlock) -> int | None:
    text = (block.text or "").strip()
    if not text:
        return None
    if matched := _MARKDOWN_HEADING.match(text):
        return len(matched[1])
    if block.type != "title":
        return None
    level = block.raw_block.get("text_level")
    content = block.raw_block.get("content")
    if level is None and isinstance(content, dict):
        level = content.get("level")
    if isinstance(level, str) and level in {"1", "2", "3", "4", "5", "6"}:
        level = int(level)
    if type(level) is int and 1 <= level <= 6:
        return level
    for depth, pattern in enumerate(_LAW_HEADINGS, 1):
        if pattern.match(text):
            return depth
    if matched := _NUMBERED_HEADING.match(text):
        return matched[0].count(".") + 1
    return len(block.section_path) + 1


def _title_pieces(
    blocks: tuple[NormalizedBlock, ...], template: ChunkingPlan
) -> tuple[_Piece, ...]:
    classified = tuple((block, _heading_level(block)) for block in blocks)
    levels = sorted({level for _, level in classified if level is not None})
    target = (
        levels[min(len(levels), template.hierarchy) - 1] if levels and template.hierarchy else None
    )
    ancestors: list[tuple[int, NormalizedBlock]] = []
    body: list[NormalizedBlock] = []
    pieces: list[_Piece] = []

    def flush() -> None:
        titles = tuple(block for _, block in ancestors)
        heading_content = titles if template.include_heading_content else ()
        group = (*heading_content, *body)
        for item in _whole_pieces((group,)):
            sources = tuple({b.block_id: b for b in (*titles, *item.blocks)}.values())
            path = tuple(block.text for block in titles if block.text)
            pieces.append(_Piece(item.content, sources, path, item.text_format, sealed=True))
        body.clear()

    for block, level in classified:
        if level is None or (target is not None and level > target):
            body.append(block)
            continue
        flush()
        while ancestors and ancestors[-1][0] >= level:
            ancestors.pop()
        ancestors.append((level, block))
        if template.title_mode == "group":
            body.append(block)
    flush()
    return tuple(pieces)


def _qa_pieces(blocks: tuple[NormalizedBlock, ...]) -> tuple[_Piece, ...]:
    pieces: list[_Piece] = []
    question = ""
    answers: list[str] = []
    sources: list[NormalizedBlock] = []

    def flush() -> None:
        if question and answers:
            answer = "\n".join(answers).strip()
            if answer:
                pieces.append(
                    _Piece(
                        f"Question: {question}\tAnswer: {answer}",
                        tuple({source.block_id: source for source in sources}.values()),
                        sources[0].section_path,
                        TextFormat.PLAIN,
                        sealed=True,
                    )
                )
        answers.clear()
        sources.clear()

    for block in blocks:
        if block.text is None:
            continue
        if block.type == "table" and block.text_format == TextFormat.HTML:
            flush()
            question = ""
            for q, a in html_question_answer_rows(block.text):
                pieces.append(
                    _Piece(
                        f"Question: {q}\tAnswer: {a}",
                        (block,),
                        block.section_path,
                        TextFormat.PLAIN,
                        sealed=True,
                    )
                )
            continue
        if block.type == "title":
            flush()
            matched = _QUESTION.fullmatch(block.text)
            question = matched[1] if matched else block.text.strip()
            sources.append(block)
            continue
        for line in block.text.splitlines():
            if matched := _QUESTION.fullmatch(line):
                flush()
                question = matched[1].strip()
                sources.append(block)
            elif question:
                answer_match = _ANSWER.fullmatch(line)
                text = answer_match[1] if answer_match else line
                if text.strip():
                    answers.append(text.strip())
                    sources.append(block)
    flush()
    return tuple(pieces)


def _is_markdown_separator(value: str) -> bool:
    cells = [cell.strip() for cell in value.strip("|").split("|")]
    return bool(cells) and all(cell.strip(":").replace("-", "") == "" for cell in cells)


def update_chunk_coverage(
    ledger: CoverageLedger,
    blocks: tuple[NormalizedBlock, ...],
    chunks: tuple[KnowledgeChunk, ...],
) -> CoverageLedger:
    chunk_ids: dict[UUID, list[UUID]] = {}
    for chunk in chunks:
        for block_id in chunk.block_ids:
            chunk_ids.setdefault(block_id, []).append(chunk.chunk_id)
    blocks_by_id = {block.block_id: block for block in blocks}
    entries = []
    for entry in ledger.entries:
        related = tuple(
            dict.fromkeys(
                chunk_id
                for block_id in entry.normalized_block_ids
                for chunk_id in chunk_ids.get(block_id, ())
            )
        )
        related_blocks = tuple(
            blocks_by_id[block_id]
            for block_id in entry.normalized_block_ids
            if block_id in blocks_by_id
        )
        warnings = list(entry.warnings)
        visual_pending = any(
            block.type in _VISUAL_TYPES and block.asset_refs for block in related_blocks
        )
        if visual_pending and "visual_point_pending" not in warnings:
            warnings.append("visual_point_pending")
        empty_source_text = bool(related_blocks) and all(
            is_empty_source_text(block) for block in related_blocks
        )
        if empty_source_text and "empty_source_text" not in warnings:
            warnings.append("empty_source_text")
        for role in ("cross_page_table_continuation", "cross_page_text_continuation"):
            if any(block.sub_type == role for block in related_blocks) and role not in warnings:
                warnings.append(role)
        if not related and not visual_pending and not empty_source_text:
            raise ChunkingError("coverage contains an unchunked searchable boundary")
        entries.append(entry.model_copy(update={"chunk_ids": related, "warnings": tuple(warnings)}))
    return ledger.model_copy(update={"entries": tuple(entries)})


def chunks_jsonl(chunks: tuple[KnowledgeChunk, ...]) -> bytes:
    return b"".join(
        (
            json.dumps(
                chunk.model_dump(mode="json"),
                ensure_ascii=False,
                separators=(",", ":"),
                sort_keys=True,
            )
            + "\n"
        ).encode()
        for chunk in chunks
    )


@dataclass(frozen=True, slots=True)
class ChunkArtifacts:
    chunks: ArtifactRecord
    coverage: ArtifactRecord
    manifest: ArtifactRecord


class ChunkArtifactWriter:
    def __init__(self, store: ArtifactStore) -> None:
        self.store = store

    def write(
        self,
        ids: ArtifactIds,
        chunks: tuple[KnowledgeChunk, ...],
        ledger: CoverageLedger,
    ) -> ChunkArtifacts:
        chunks_record = self.store.write_immutable(
            ids,
            PurePosixPath("derived/chunks.jsonl"),
            BytesIO(chunks_jsonl(chunks)),
        )
        coverage_record = self.store.write_immutable(
            ids,
            PurePosixPath("manifests/coverage.chunked.json"),
            BytesIO(coverage_json(ledger)),
        )
        manifest_payload = {
            "artifacts": [chunks_record.as_json(), coverage_record.as_json()],
            "schemaVersion": 1,
        }
        manifest_record = self.store.write_immutable(
            ids,
            PurePosixPath("manifests/chunking.json"),
            BytesIO(
                (
                    json.dumps(
                        manifest_payload,
                        ensure_ascii=False,
                        separators=(",", ":"),
                        sort_keys=True,
                    )
                    + "\n"
                ).encode()
            ),
        )
        return ChunkArtifacts(chunks_record, coverage_record, manifest_record)
