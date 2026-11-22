from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePosixPath
from typing import Literal, overload
from uuid import UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field, JsonValue, field_validator

from src.modules.knowledge.artifacts.path_policy import ArtifactPathError, validate_relative_path
from src.modules.knowledge.enums import KnowledgeErrorCategory

SourceFormat = Literal["content_list_v2", "content_list", "middle", "derived", "native"]
_SOURCE_PRIORITY: dict[SourceFormat, int] = {
    "content_list_v2": 0,
    "content_list": 1,
    "middle": 2,
    "derived": 3,
    "native": 4,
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
    "seal",
    "page_footnote",
}
_TYPE_ALIASES = {
    "ref_text": "reference",
    "aside_text": "aside",
    "equation_interline": "equation",
    "seal": "image",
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


class SemanticContent(BaseModel):
    """Typed source aggregate provenance, captured once before effective assembly."""

    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)
    text: str | None = Field(default=None, max_length=1_000_000, repr=False)
    text_format: TextFormat | None = None
    language: str | None = None
    math_type: str | None = None
    structure: tuple[JsonValue, ...] = Field(default=(), max_length=10_000, repr=False)
    captions: tuple[str, ...] = Field(default=(), repr=False)
    footnotes: tuple[str, ...] = Field(default=(), repr=False)
    asset_refs: tuple[AssetReference, ...] = ()

    @property
    def sha256(self) -> str:
        value = self.model_dump(mode="json", exclude={"text_format"})
        value["captions"] = "\n".join(self.captions)
        value["footnotes"] = "\n".join(self.footnotes)
        return hashlib.sha256(
            json.dumps(
                value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
            ).encode()
        ).hexdigest()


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
    language: str | None = Field(default=None, max_length=128)
    math_type: str | None = Field(default=None, max_length=128)
    structure: tuple[JsonValue, ...] = Field(default=(), max_length=10_000)
    captions: tuple[str, ...] = ()
    footnotes: tuple[str, ...] = ()
    asset_refs: tuple[AssetReference, ...] = ()
    raw_block: dict[str, object]
    raw_block_sha256: str = Field(min_length=64, max_length=64)
    fragment_semantics: Literal["local", "aggregate", "unresolved"] = "local"
    source_aggregate: SemanticContent | None = Field(default=None, repr=False)
    aggregate_member_ids: tuple[UUID, ...] = Field(default=(), max_length=100_000)
    aggregate_unresolved_member_ids: tuple[UUID, ...] = Field(default=(), max_length=100_000)

    def semantic_content(self) -> SemanticContent:
        return SemanticContent.model_validate(
            {k: getattr(self, k) for k in SemanticContent.model_fields}
        )

    @field_validator("structure")
    @classmethod
    def bounded_structure(cls, value: tuple[JsonValue, ...]) -> tuple[JsonValue, ...]:
        if len(json.dumps(value, ensure_ascii=False).encode()) > 1_000_000:
            raise ValueError("normalized structure exceeds byte budget")
        return value


def is_empty_source_text(block: NormalizedBlock) -> bool:
    """Recognize empty provider layouts without dropping unknown content."""
    if block.text not in (None, "") or block.asset_refs or block.captions or block.footnotes:
        return False
    raw = block.raw_block
    if raw.get("type") != block.type:
        return False
    fields = set(raw) - {"type", "page_idx", "page_index", "bbox", "page_size"}
    if block.type == "text":
        return fields == {"text"} and raw.get("text") == ""
    if fields != {"content"}:
        return False
    content = raw.get("content")
    if block.type == "paragraph":
        return content == {"paragraph_content": []}
    return block.type == "index" and content == {"list_items": [], "list_type": "text_list"}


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
        section_levels: list[tuple[int, str]] = []
        for candidate in owners:
            block = self._normalize_candidate(candidate, len(drafts), section_path)
            title = block.text
            if block.type == "title" and title:
                level = _title_level(block.raw_block)
                while section_levels and section_levels[-1][0] >= level:
                    section_levels.pop()
                block = block.model_copy(
                    update={"section_path": tuple(title for _, title in section_levels)}
                )
                section_levels.append((level, title))
                section_path = tuple(title for _, title in section_levels)
            draft_indices[candidate.pointer] = len(drafts)
            drafts.append(block)
            owner_ids[candidate.dedupe_key] = block.block_id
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
                        if (
                            continuation.pointer not in draft_indices
                            and owner.pointer not in draft_indices
                        ):
                            continue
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
                        update={
                            "sub_type": role,
                            "parent_block_id": parent.block_id,
                            "fragment_semantics": "local"
                            if current.text or current.asset_refs
                            else "unresolved",
                        }
                    )
                    if not current.text and not current.asset_refs:
                        drafts[owner_index] = parent.model_copy(
                            update={
                                "fragment_semantics": "aggregate",
                                "source_aggregate": parent.source_aggregate
                                or parent.semantic_content(),
                            }
                        )
        drafts = [
            item.model_copy(
                update={
                    "aggregate_member_ids": tuple(
                        child.block_id
                        for child in drafts
                        if child.parent_block_id == item.block_id
                        and child.sub_type
                        in {"cross_page_table_continuation", "cross_page_text_continuation"}
                    ),
                    "aggregate_unresolved_member_ids": tuple(
                        child.block_id
                        for child in drafts
                        if child.parent_block_id == item.block_id
                        and child.fragment_semantics == "unresolved"
                        and child.sub_type
                        in {"cross_page_table_continuation", "cross_page_text_continuation"}
                    ),
                }
            )
            if item.source_aggregate is not None
            else item
            for item in drafts
        ]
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
            if candidate.pointer in draft_indices:
                continue
            canonical = owner_ids.get(candidate.dedupe_key)
            if candidate.original_page is None:
                raise MinerUNormalizationError(KnowledgeErrorCategory.MINERU_OUTPUT_UNSUPPORTED)
            if canonical is None:
                # Context pages can yield different blocks across segments.
                # Their raw output is retained, but only the owning segment
                # contributes canonical blocks and verifiable links.
                continue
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
        dom_path = raw.get("dom_path")
        pointer = f"/{representation.segment_id}/{representation.source_file}/{ordinal}"
        if representation.source_file == "main.html" and isinstance(dom_path, str):
            pointer = f"{pointer}{dom_path}"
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
        block_type = _TYPE_ALIASES.get(raw_type, raw_type)
        level = normalized_source.get("text_level")
        if block_type == "text" and type(level) is int and 1 <= level <= 6:
            block_type = "title"
        if block_type not in _KNOWN_TYPES:
            raise MinerUNormalizationError(KnowledgeErrorCategory.MINERU_OUTPUT_UNSUPPORTED)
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
            normalized_source.get(
                "footnote",
                normalized_source.get("footnotes", normalized_source.get(f"{raw_type}_footnote")),
            )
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
        asset_refs = self._assets(normalized_source, candidate.representation)
        if block_type == "image" and not asset_refs and self.source_image is not None:
            asset_refs = (self.source_image,)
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
                else "normalized_1000"
                if candidate.representation.source_format in {"content_list", "content_list_v2"}
                and _float_tuple(normalized_source.get("bbox"), 4) is not None
                else None
            ),
            section_path=section_path,
            reading_order=reading_order,
            text=text,
            language=_semantic_label(normalized_source, "code_language"),
            math_type=_semantic_label(normalized_source, "math_type"),
            structure=_semantic_structure(normalized_source),
            text_format=text_format,
            captions=captions,
            footnotes=footnotes,
            asset_refs=asset_refs,
            raw_block=raw,
            raw_block_sha256=candidate.raw_hash,
        )

    def _assets(
        self, raw: dict[str, object], representation: SegmentRepresentation
    ) -> tuple[AssetReference, ...]:
        references: list[AssetReference] = []
        paths = [raw.get(key) for key in ("img_path", "image_path", "asset_path")]
        content = raw.get("content")
        if isinstance(content, dict):
            image_source = content.get("image_source")
            if isinstance(image_source, dict):
                paths.append(image_source.get("path"))
        for value in paths:
            if not isinstance(value, str) or not value:
                continue
            try:
                relative = validate_relative_path(value)
            except ArtifactPathError:
                continue
            member = PurePosixPath(representation.source_file).parent / relative
            reference = self.assets.get(f"{representation.segment_id}:{member}")
            if reference is None:
                reference = self.assets.get(value)
            if reference is not None:
                references.append(reference)
        return tuple(dict.fromkeys(references))


def _title_level(raw: dict[str, object]) -> int:
    level = raw.get("text_level")
    structured = raw.get("content")
    if level is None and isinstance(structured, dict):
        level = structured.get("level")
    if isinstance(level, str) and level in "123456" and len(level) == 1:
        level = int(level)
    return level if type(level) is int and 1 <= level <= 6 else 1


def _semantic_label(raw: dict[str, object], key: str) -> str | None:
    structured = raw.get("content")
    value = structured.get(key) if isinstance(structured, dict) else raw.get(key)
    return value if isinstance(value, str) else None


def _semantic_structure(raw: dict[str, object]) -> tuple[JsonValue, ...]:
    """Capture observed text structure once; downstream uses the typed field."""
    from pydantic import TypeAdapter

    content = raw.get("content")
    level = raw.get("text_level")
    if raw.get("type") in {"text", "title"} and type(level) is int and 1 <= level <= 6:
        return ({"type": "title", "content": {"level": level}},)
    if raw.get("type") not in {"paragraph", "title", "list", "index"} or not isinstance(
        content, dict
    ):
        return ()
    return (TypeAdapter(JsonValue).validate_python({"type": raw["type"], "content": content}),)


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
    if "item_content" in value:
        body = _structured_content_text(value["item_content"])
        prefix = value.get("prefix")
        return (
            f"{prefix} {body}" if body is not None and isinstance(prefix, str) and prefix else body
        )
    for key in (
        "title_content",
        "paragraph_content",
        "math_content",
        "seal_content",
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
