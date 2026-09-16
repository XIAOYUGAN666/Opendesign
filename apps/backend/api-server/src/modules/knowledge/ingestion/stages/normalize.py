from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal, overload
from uuid import UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field

from src.modules.knowledge.enums import KnowledgeErrorCategory

SourceFormat = Literal["content_list_v2", "content_list", "middle", "derived"]
_SOURCE_PRIORITY: dict[SourceFormat, int] = {
    "content_list_v2": 0,
    "content_list": 1,
    "middle": 2,
    "derived": 3,
}
_KNOWN_TYPES = {
    "text",
    "paragraph",
    "title",
    "image",
    "chart",
    "table",
    "equation",
    "formula",
    "code",
    "algorithm",
    "list",
    "index",
    "header",
    "footer",
    "page_number",
    "aside",
    "reference",
    "footnote",
    "caption",
}
_TYPE_ALIASES = {
    "equation_interline": "equation",
    "page_header": "header",
    "page_footer": "footer",
    "page_aside_text": "aside",
    "page_footnote": "page_footnote",
}


class MinerUNormalizationError(RuntimeError):
    def __init__(self, category: KnowledgeErrorCategory) -> None:
        self.category = category
        super().__init__(category.value)


class TextFormat(StrEnum):
    PLAIN = "plain"
    MARKDOWN = "markdown"
    HTML = "html"
    LATEX = "latex"
    CODE = "code"


class AssetReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    relative_path: str = Field(min_length=1)
    size_bytes: int = Field(ge=0)
    sha256: str = Field(min_length=64, max_length=64)


class NormalizedBlock(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    block_id: UUID
    source_format: SourceFormat
    source_pointer: str
    type: str
    sub_type: str | None = None
    parent_block_id: UUID | None = None
    previous_block_id: UUID | None = None
    next_block_id: UUID | None = None
    page_index: int | None = None
    bbox: tuple[float, float, float, float] | None = None
    page_size: tuple[float, float] | None = None
    bbox_coordinate_space: str | None = None
    section_path: tuple[str, ...] = ()
    reading_order: int = Field(ge=0)
    text: str | None = None
    text_format: TextFormat | None = None
    captions: tuple[str, ...] = ()
    footnotes: tuple[str, ...] = ()
    asset_refs: tuple[AssetReference, ...] = ()
    raw_block: dict[str, object]
    raw_block_sha256: str = Field(min_length=64, max_length=64)


def is_empty_source_text(block: NormalizedBlock) -> bool:
    """Only an actually empty MinerU text item, never an unsupported boundary."""
    return (
        block.type == "text"
        and block.text in (None, "")
        and not block.asset_refs
        and not block.captions
        and not block.footnotes
        and block.raw_block.get("type") == "text"
        and block.raw_block.get("text") == ""
        and set(block.raw_block) <= {"type", "text", "page_idx", "page_index", "bbox", "page_size"}
    )


class SegmentRepresentation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    segment_id: str = Field(min_length=1)
    source_format: SourceFormat
    source_file: str = Field(min_length=1)
    blocks: list[dict[str, object]]
    page_map: dict[int, int]
    core_original_pages: frozenset[int]
    table_merge_owner_ordinals: dict[int, int] = Field(default_factory=dict)
    text_merge_owner_ordinals: dict[int, int] = Field(default_factory=dict)


class OverlapObservation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    source_pointer: str
    raw_block_sha256: str
    original_page_index: int
    canonical_block_id: UUID
    decision: Literal["overlap_non_owner"] = "overlap_non_owner"


@dataclass(frozen=True, slots=True)
class NormalizationResult:
    blocks: tuple[NormalizedBlock, ...]
    overlap_observations: tuple[OverlapObservation, ...]


@dataclass(frozen=True, slots=True)
class _Candidate:
    representation: SegmentRepresentation
    ordinal: int
    raw: dict[str, object]
    enrichment: dict[str, object]
    pointer: str
    raw_hash: str
    original_page: int | None

    @property
    def dedupe_key(self) -> tuple[int | None, str]:
        return self.original_page, self.raw_hash


class MinerUNormalizer:
    def __init__(
        self,
        version_id: UUID,
        assets: dict[str, AssetReference],
        *,
        source_image: AssetReference | None = None,
    ) -> None:
        self.version_id = version_id
        self.assets = assets
        self.source_image = source_image

    def normalize(self, representations: tuple[SegmentRepresentation, ...]) -> NormalizationResult:
        selected = self._select_representations(representations)
        candidates = tuple(
            self._candidate(
                representation,
                ordinal,
                raw,
                self._enrichment(representations, representation, ordinal, raw),
            )
            for representation in selected
            for ordinal, raw in enumerate(representation.blocks)
        )
        candidates_by_location = {
            (item.representation.segment_id, item.ordinal): item for item in candidates
        }
        owners = tuple(
            item
            for item in candidates
            if item.original_page is None
            or item.original_page in item.representation.core_original_pages
        )
        drafts: list[NormalizedBlock] = []
        owner_ids: dict[tuple[int | None, str], UUID] = {}
        draft_indices: dict[str, int] = {}
        section_path: tuple[str, ...] = ()
        for candidate in owners:
            block = self._normalize_candidate(candidate, len(drafts), section_path)
            draft_indices[candidate.pointer] = len(drafts)
            drafts.append(block)
            owner_ids[candidate.dedupe_key] = block.block_id
            if block.type == "title" and block.text:
                section_path = (block.text,)
            for ordinal, value in enumerate(block.captions):
                drafts.append(self._derived_child(block, "caption", ordinal, value, len(drafts)))
            for ordinal, value in enumerate(block.footnotes):
                drafts.append(self._derived_child(block, "footnote", ordinal, value, len(drafts)))
        for representation in selected:
            for role, links in (
                ("cross_page_table_continuation", representation.table_merge_owner_ordinals),
                ("cross_page_text_continuation", representation.text_merge_owner_ordinals),
            ):
                for continuation_ordinal, owner_ordinal in links.items():
                    try:
                        continuation = candidates_by_location[
                            (representation.segment_id, continuation_ordinal)
                        ]
                        owner = candidates_by_location[(representation.segment_id, owner_ordinal)]
                        continuation_index = draft_indices[continuation.pointer]
                        owner_index = draft_indices[owner.pointer]
                    except KeyError:
                        raise MinerUNormalizationError(
                            KnowledgeErrorCategory.MINERU_OUTPUT_UNSUPPORTED
                        ) from None
                    current = drafts[continuation_index]
                    parent = drafts[owner_index]
                    allowed_types = (
                        {"table"}
                        if role == "cross_page_table_continuation"
                        else {
                            "paragraph",
                            "text",
                        }
                    )
                    if (
                        current.type not in allowed_types
                        or parent.type not in allowed_types
                        or current.text is not None
                        or current.asset_refs
                        or current.captions
                        or current.footnotes
                        or current.sub_type is not None
                        or not parent.text
                        or current.page_index is None
                        or parent.page_index is None
                        or current.page_index <= parent.page_index
                    ):
                        raise MinerUNormalizationError(
                            KnowledgeErrorCategory.MINERU_OUTPUT_UNSUPPORTED
                        )
                    drafts[continuation_index] = current.model_copy(
                        update={"sub_type": role, "parent_block_id": parent.block_id}
                    )
        linked = tuple(
            item.model_copy(
                update={
                    "previous_block_id": drafts[index - 1].block_id if index else None,
                    "next_block_id": (
                        drafts[index + 1].block_id if index + 1 < len(drafts) else None
                    ),
                    "reading_order": index,
                }
            )
            for index, item in enumerate(drafts)
        )
        overlaps: list[OverlapObservation] = []
        for candidate in candidates:
            if candidate in owners:
                continue
            canonical = owner_ids.get(candidate.dedupe_key)
            if canonical is None or candidate.original_page is None:
                raise MinerUNormalizationError(KnowledgeErrorCategory.MINERU_OUTPUT_UNSUPPORTED)
            overlaps.append(
                OverlapObservation(
                    source_pointer=candidate.pointer,
                    raw_block_sha256=candidate.raw_hash,
                    original_page_index=candidate.original_page,
                    canonical_block_id=canonical,
                )
            )
        return NormalizationResult(linked, tuple(overlaps))

    @staticmethod
    def _select_representations(
        values: tuple[SegmentRepresentation, ...],
    ) -> tuple[SegmentRepresentation, ...]:
        selected: dict[str, SegmentRepresentation] = {}
        for value in values:
            current = selected.get(value.segment_id)
            if (
                current is None
                or _SOURCE_PRIORITY[value.source_format] < _SOURCE_PRIORITY[current.source_format]
            ):
                selected[value.segment_id] = value
        return tuple(selected.values())

    @staticmethod
    def _candidate(
        representation: SegmentRepresentation,
        ordinal: int,
        raw: dict[str, object],
        enrichment: dict[str, object],
    ) -> _Candidate:
        pointer = f"/{representation.segment_id}/{representation.source_file}/{ordinal}"
        raw_hash = _canonical_sha(raw)
        local_page = raw.get("page_idx", raw.get("page_index"))
        original = representation.page_map.get(local_page) if isinstance(local_page, int) else None
        return _Candidate(representation, ordinal, raw, enrichment, pointer, raw_hash, original)

    @staticmethod
    def _enrichment(
        representations: tuple[SegmentRepresentation, ...],
        selected: SegmentRepresentation,
        ordinal: int,
        raw: dict[str, object],
    ) -> dict[str, object]:
        enriched: dict[str, object] = {}
        fallbacks = sorted(
            (
                item
                for item in representations
                if item.segment_id == selected.segment_id
                and _SOURCE_PRIORITY[item.source_format] > _SOURCE_PRIORITY[selected.source_format]
                and ordinal < len(item.blocks)
            ),
            key=lambda item: _SOURCE_PRIORITY[item.source_format],
            reverse=True,
        )
        for fallback in fallbacks:
            candidate = fallback.blocks[ordinal]
            if candidate.get("type") != raw.get("type"):
                continue
            selected_text, _ = _extract_text(raw, str(raw.get("type", "")))
            fallback_text, _ = _extract_text(candidate, str(candidate.get("type", "")))
            if selected_text and fallback_text and selected_text != fallback_text:
                continue
            enriched.update(candidate)
        return enriched

    def _normalize_candidate(
        self,
        candidate: _Candidate,
        reading_order: int,
        section_path: tuple[str, ...],
    ) -> NormalizedBlock:
        raw = copy.deepcopy(candidate.raw)
        normalized_source = {**candidate.enrichment, **raw}
        raw_type = str(normalized_source.get("type", "unknown")).casefold()
        block_type = _TYPE_ALIASES.get(
            raw_type, raw_type if raw_type in _KNOWN_TYPES else "unknown"
        )
        text, text_format = _extract_text(normalized_source, raw_type)
        structured = normalized_source.get("content")
        captions = _strings(
            normalized_source.get(
                "caption",
                normalized_source.get("table_caption", normalized_source.get("code_caption")),
            )
        ) or _structured_named_strings(
            structured,
            (
                "image_caption",
                "table_caption",
                "chart_caption",
                "code_caption",
                "algorithm_caption",
            ),
        )
        footnotes = _strings(
            normalized_source.get("footnote", normalized_source.get("footnotes"))
        ) or _structured_named_strings(
            structured,
            (
                "image_footnote",
                "table_footnote",
                "chart_footnote",
                "code_footnote",
                "algorithm_footnote",
            ),
        )
        asset_refs = self._assets(normalized_source)
        if block_type == "image" and not asset_refs and self.source_image is not None:
            asset_refs = (self.source_image,)
        if block_type == "unknown" and text is None and not asset_refs:
            raise MinerUNormalizationError(KnowledgeErrorCategory.MINERU_OUTPUT_UNSUPPORTED)
        block_id = uuid5(self.version_id, candidate.pointer + "\0" + candidate.raw_hash)
        return NormalizedBlock(
            block_id=block_id,
            source_format=candidate.representation.source_format,
            source_pointer=candidate.pointer,
            type=block_type,
            sub_type=(
                str(normalized_source["sub_type"])
                if normalized_source.get("sub_type") is not None
                else None
            ),
            page_index=candidate.original_page,
            bbox=_float_tuple(normalized_source.get("bbox"), 4),
            page_size=_float_tuple(normalized_source.get("page_size"), 2),
            bbox_coordinate_space=(
                str(normalized_source["bbox_coordinate_space"])
                if normalized_source.get("bbox_coordinate_space") is not None
                else None
            ),
            section_path=section_path,
            reading_order=reading_order,
            text=text,
            text_format=text_format,
            captions=captions,
            footnotes=footnotes,
            asset_refs=asset_refs,
            raw_block=raw,
            raw_block_sha256=candidate.raw_hash,
        )

    def _assets(self, raw: dict[str, object]) -> tuple[AssetReference, ...]:
        references: list[AssetReference] = []
        paths = [raw.get(key) for key in ("img_path", "image_path", "asset_path")]
        content = raw.get("content")
        if isinstance(content, dict):
            image_source = content.get("image_source")
            if isinstance(image_source, dict):
                paths.append(image_source.get("path"))
        for value in paths:
            if isinstance(value, str) and value in self.assets:
                references.append(self.assets[value])
        return tuple(dict.fromkeys(references))

    def _derived_child(
        self,
        parent: NormalizedBlock,
        kind: Literal["caption", "footnote"],
        ordinal: int,
        value: str,
        reading_order: int,
    ) -> NormalizedBlock:
        raw: dict[str, object] = {"kind": kind, "text": value}
        pointer = f"{parent.source_pointer}/{kind}/{ordinal}"
        raw_hash = _canonical_sha(raw)
        return NormalizedBlock(
            block_id=uuid5(self.version_id, pointer + "\0" + raw_hash),
            source_format="derived",
            source_pointer=pointer,
            type="footnote" if kind == "footnote" else "caption",
            sub_type=kind,
            parent_block_id=parent.block_id,
            page_index=parent.page_index,
            section_path=parent.section_path,
            reading_order=reading_order,
            text=value,
            text_format=TextFormat.PLAIN,
            raw_block=raw,
            raw_block_sha256=raw_hash,
        )


def _canonical_sha(value: dict[str, object]) -> str:
    encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()
    return hashlib.sha256(encoded).hexdigest()


def _strings(value: object) -> tuple[str, ...]:
    if isinstance(value, str):
        return (value,) if value.strip() else ()
    if isinstance(value, list):
        return tuple(item for item in value if isinstance(item, str) and item.strip())
    return ()


def _structured_named_strings(value: object, keys: tuple[str, ...]) -> tuple[str, ...]:
    if not isinstance(value, dict):
        return ()
    return tuple(
        text
        for key in keys
        if key in value
        if (text := _structured_content_text(value[key])) is not None
    )


def _extract_text(raw: dict[str, object], raw_type: str) -> tuple[str | None, TextFormat | None]:
    candidates: tuple[tuple[str, TextFormat], ...]
    if raw_type in {"equation", "equation_interline", "formula"}:
        candidates = (
            ("latex", TextFormat.LATEX),
            ("content", TextFormat.LATEX),
            ("text", TextFormat.PLAIN),
        )
    elif raw_type in {"code", "algorithm"}:
        candidates = (
            ("code_body", TextFormat.CODE),
            ("code", TextFormat.CODE),
            ("content", TextFormat.CODE),
            ("text", TextFormat.CODE),
        )
    elif raw_type == "table":
        candidates = (
            ("table_body", TextFormat.MARKDOWN),
            ("markdown", TextFormat.MARKDOWN),
            ("content", TextFormat.HTML),
            ("html", TextFormat.HTML),
            ("text", TextFormat.PLAIN),
        )
    else:
        candidates = (
            ("text", TextFormat.PLAIN),
            ("content", TextFormat.PLAIN),
            ("markdown", TextFormat.MARKDOWN),
            ("html", TextFormat.HTML),
            ("latex", TextFormat.LATEX),
            ("code", TextFormat.CODE),
        )
    for key, text_format in candidates:
        value = raw.get(key)
        if isinstance(value, str) and value.strip():
            return value, text_format
        if key == "content":
            structured = _structured_content_text(value)
            if structured is not None:
                return structured, text_format
    return None, None


def _structured_content_text(value: object) -> str | None:
    if isinstance(value, str):
        return value if value.strip() else None
    if isinstance(value, list):
        parts = tuple(
            text for item in value if (text := _structured_content_text(item)) is not None
        )
        return "".join(parts) or None
    if not isinstance(value, dict):
        return None
    for key in (
        "title_content",
        "paragraph_content",
        "math_content",
        "code_content",
        "algorithm_content",
        "page_header_content",
        "page_footer_content",
        "page_number_content",
        "page_aside_text_content",
        "page_footnote_content",
        "item_content",
    ):
        if key in value:
            return _structured_content_text(value[key])
    if "list_items" in value and isinstance(value["list_items"], list):
        items = tuple(
            text
            for item in value["list_items"]
            if (text := _structured_content_text(item)) is not None
        )
        return "\n".join(items) or None
    for key in ("html", "c", "content", "children"):
        if key in value:
            return _structured_content_text(value[key])
    return None


@overload
def _float_tuple(value: object, length: Literal[2]) -> tuple[float, float] | None: ...


@overload
def _float_tuple(value: object, length: Literal[4]) -> tuple[float, float, float, float] | None: ...


def _float_tuple(value: object, length: Literal[2, 4]) -> tuple[float, ...] | None:
    if not isinstance(value, (list, tuple)) or len(value) != length:
        return None
    if not all(isinstance(item, (int, float)) for item in value):
        return None
    return tuple(float(item) for item in value)
