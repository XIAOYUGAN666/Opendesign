from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid5

from src.modules.knowledge.indexing.profile import KnowledgeIndexProfile
from src.modules.knowledge.ingestion.compilation.contracts import CompilationRecord, DocumentProduct
from src.modules.knowledge.ingestion.compilation.evidence import SourceScope
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunk
from src.modules.knowledge.ingestion.stages.enrich import (
    ChunkEnhancement,
    MetadataField,
    MetadataValue,
)
from src.modules.knowledge.retrieval.contracts import (
    DocumentLocation,
    PageLocation,
    SheetLocation,
    SlideLocation,
    WebLocation,
)
from src.modules.knowledge.retrieval.profile import TEXT_PAYLOAD_BYTE_CAP, text_payload_nfd_bytes

_STANDARD = re.compile(
    r"(?<![A-Z0-9])[A-Z]{2,8}(?:\s*[/／]\s*[A-Z]{1,4})?\s*\d{3,}(?:[‐‑–—-]\d{2,4})?(?![A-Z0-9])",
    re.IGNORECASE,
)
_CLAUSE = re.compile(r"(?<![\d.])\d+(?:\.\d+){1,5}(?![\d.])|第[零一二三四五六七八九十百千\d]+条")
_CELL = re.compile(r"\$?([A-Z]{1,3})\$?([1-9]\d*)(?::\$?([A-Z]{1,3})\$?([1-9]\d*))?", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class ProjectedPoint:
    id: UUID
    payload: dict[str, Any]
    embed_content: str | None
    embed_title: str | None = None


def exact_key(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).translate(str.maketrans("‐‑–—", "----"))
    return "".join(normalized.upper().split())


def _cell_span(location: SheetLocation) -> dict[str, str | int] | None:
    if not location.cell_range or (cells := _CELL.fullmatch(location.cell_range)) is None:
        return None

    def column(label: str) -> int:
        number = 0
        for letter in label.upper():
            number = 26 * number + ord(letter) - ord("A") + 1
        return number

    first_column, first_row, last_column, last_row = cells.groups()
    a, b = sorted((column(first_column), column(last_column or first_column)))
    c, d = sorted((int(first_row), int(last_row or first_row)))
    return {
        "sheet_name": location.sheet_name,
        "row_first": c,
        "row_last": d,
        "column_first": a,
        "column_last": b,
    }


def embedding_text(value: str) -> str | None:
    value = value.strip()
    if text_payload_nfd_bytes(value) > TEXT_PAYLOAD_BYTE_CAP:
        left, right = 0, min(len(value), TEXT_PAYLOAD_BYTE_CAP)
        while left < right:
            boundary = (left + right + 1) // 2
            if text_payload_nfd_bytes(value[:boundary]) <= TEXT_PAYLOAD_BYTE_CAP:
                left = boundary
            else:
                right = boundary - 1
        value = value[:left]
    return value or None


def _ownership(scope: SourceScope, profile: KnowledgeIndexProfile) -> dict[str, Any]:
    return {
        "knowledge_base_id": str(scope.knowledge_base_id),
        "document_id": str(scope.document_id),
        "source_revision_id": str(scope.source_revision_id),
        "canonical_revision_id": str(scope.canonical_revision_id),
        "source_revision_ids": [str(scope.source_revision_id)],
        "canonical_revision_ids": [str(scope.canonical_revision_id)],
        "scope": "document",
        "encoding_id": profile.encoding_id,
        "dense_space_id": profile.dense_space_id,
    }


def project_chunk(
    scope: SourceScope,
    chunk: KnowledgeChunk,
    title: str,
    profile: KnowledgeIndexProfile,
    extras: ChunkEnhancement | None = None,
    *,
    block_types: tuple[str, ...] = (),
) -> ProjectedPoint:
    extras = extras or ChunkEnhancement()
    vector_field = {
        "body": chunk.content,
        "questions": "\n".join(extras.questions),
        "summary": extras.summary or "",
    }[profile.vector_input]
    exact_source = " ".join((title, *chunk.section_path, chunk.content))
    locations = chunk.source_locations
    return ProjectedPoint(
        id=uuid5(scope.canonical_revision_id, f"{profile.encoding_id}/chunk/{chunk.chunk_id}"),
        payload={
            **_ownership(scope, profile),
            "kind": "chunk",
            "role": "body",
            "chunk_id": str(chunk.chunk_id),
            "ordinal": chunk.ordinal,
            "document_name": title,
            "section_path": list(chunk.section_path),
            "search_text": "\n".join(filter(None, (chunk.content, extras.visual_description))),
            "body_length": len(chunk.content),
            "preview": (chunk.content or extras.visual_description or "")[:480],
            "cell_spans": [
                span
                for item in locations
                if isinstance(item, SheetLocation) and (span := _cell_span(item))
            ],
            "keywords": list(extras.keywords),
            "tags": list(extras.tags),
            "questions": list(extras.questions),
            "summary": extras.summary,
            "block_type": list(block_types),
            "standard_number": sorted(
                {exact_key(item.group()) for item in _STANDARD.finditer(exact_source)}
            ),
            "clause_number": sorted(
                {exact_key(item.group()) for item in _CLAUSE.finditer(exact_source)}
            ),
            "physical_page": sorted(
                {item.physical_page for item in locations if isinstance(item, PageLocation)}
            ),
            "printed_label": sorted(
                {
                    item.printed_label
                    for item in locations
                    if isinstance(item, PageLocation) and item.printed_label
                }
            ),
            "slide_number": sorted(
                {item.slide_number for item in locations if isinstance(item, SlideLocation)}
            ),
            "sheet_name": sorted(
                {item.sheet_name for item in locations if isinstance(item, SheetLocation)}
            ),
            "paragraph": sorted(
                {item.paragraph for item in locations if isinstance(item, DocumentLocation)}
            ),
            "web_fragment": sorted(
                {
                    item.fragment
                    for item in locations
                    if isinstance(item, WebLocation) and item.fragment
                }
            ),
            "media": bool(chunk.asset_refs),
            "source_locations": [item.model_dump(mode="json", by_alias=True) for item in locations],
        },
        embed_content=embedding_text(vector_field),
        embed_title=embedding_text(title),
    )


def project_metadata(
    scope: SourceScope,
    profile: KnowledgeIndexProfile,
    metadata_revision: int,
    definitions: dict[str, MetadataField],
    values: dict[str, MetadataValue],
) -> ProjectedPoint:
    typed: dict[str, dict[str, MetadataValue]] = {}
    for name, value in values.items():
        field = definitions.get(name)
        if field is not None:
            typed.setdefault(field.kind, {})[name] = (
                f"{value}T00:00:00Z" if field.kind == "date" else value
            )
    return ProjectedPoint(
        uuid5(scope.canonical_revision_id, f"{profile.encoding_id}/metadata/{metadata_revision}"),
        {
            **_ownership(scope, profile),
            "kind": "metadata",
            "role": "document",
            "metadata_revision": metadata_revision,
            "metadata": typed,
            "metadata_values": values,
        },
        None,
    )


def project_compilation(
    scope: SourceScope,
    profile: KnowledgeIndexProfile,
    product: DocumentProduct,
    record: CompilationRecord,
) -> ProjectedPoint:
    content = "\n".join(filter(None, (record.title, record.text)))
    chunk_ids = tuple(dict.fromkeys(str(source.chunk_id) for source in record.sources))
    kind = product.template.kind
    return ProjectedPoint(
        uuid5(scope.canonical_revision_id, f"{profile.encoding_id}/compiled/{kind}/{record.id}"),
        {
            **_ownership(scope, profile),
            "kind": kind,
            "role": record.role,
            "record_id": str(record.id),
            "title": record.title,
            "search_text": content,
            "key": record.key,
            "ordinal": record.ordinal,
            "parent_id": str(record.parent_id) if record.parent_id else None,
            "from_id": str(record.from_id) if record.from_id else None,
            "to_id": str(record.to_id) if record.to_id else None,
            "category": record.category,
            "verified": record.verified,
            "date_text": record.date_text,
            "date_precision": record.date_precision,
            "date": f"{record.date_value.isoformat()}T00:00:00Z" if record.date_value else None,
            "slug": record.slug,
            "source_chunk_ids": list(chunk_ids),
        },
        embedding_text(content)
        if record.role in {"summary", "entity", "section", "claim"}
        else None,
    )
