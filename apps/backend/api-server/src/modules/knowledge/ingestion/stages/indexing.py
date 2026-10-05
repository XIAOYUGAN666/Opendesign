from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field

from src.modules.knowledge.composition import DenseEmbedding, SparseEmbedding
from src.modules.knowledge.enums import PointKind, SourceKind
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunk
from src.modules.knowledge.ingestion.stages.coverage import CoverageLedger
from src.modules.knowledge.ingestion.stages.embed import EmbeddingBatch
from src.modules.knowledge.ingestion.stages.normalize import NormalizedBlock
from src.modules.knowledge.integrations.qdrant import (
    KnowledgePayload,
    KnowledgePoint,
    PointVerification,
    SparseVectorValues,
)

_MAX_RAW_STRING_BYTES = 65_536
_SENSITIVE_KEY = re.compile(
    r"(?:api[_-]?key|authorization|credential|password|request[_-]?body|secret|token|vector|embedding)",
    re.IGNORECASE,
)
_WINDOWS_PATH = re.compile(r"^[a-zA-Z]:[\\/]")
_BASE64_BLOB = re.compile(r"^[A-Za-z0-9+/]{256,}={0,2}$")


class IndexingSource(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    knowledge_base_id: UUID
    document_id: UUID
    version_id: UUID
    source_kind: SourceKind
    source_filename: str = Field(min_length=1)
    source_mime_type: str = Field(min_length=1)
    source_sha256: str = Field(min_length=64, max_length=64)
    mineru_model: str | None = None
    mineru_output_version: str | None = None
    created_at: datetime


class _VectorStore(Protocol):
    async def ensure_schema(self) -> None: ...

    async def upsert_points(
        self, knowledge_base_id: UUID, points: tuple[KnowledgePoint, ...]
    ) -> None: ...

    async def verify_points(
        self, knowledge_base_id: UUID, point_ids: tuple[UUID, ...]
    ) -> PointVerification: ...


@dataclass(frozen=True, slots=True)
class IndexingResult:
    points: tuple[KnowledgePoint, ...]
    verification: PointVerification


class KnowledgeIndexingStage:
    def __init__(self, store: _VectorStore) -> None:
        self.store = store

    async def index(
        self,
        source: IndexingSource,
        chunks: tuple[KnowledgeChunk, ...],
        blocks: tuple[NormalizedBlock, ...],
        embeddings: EmbeddingBatch,
    ) -> IndexingResult:
        points = build_knowledge_points(source, chunks, blocks, embeddings)
        await self.store.ensure_schema()
        await self.store.upsert_points(source.knowledge_base_id, points)
        verification = await self.store.verify_points(
            source.knowledge_base_id, tuple(point.point_id for point in points)
        )
        _verify_written_points(source.version_id, points, verification)
        return IndexingResult(points, verification)


def build_knowledge_points(
    source: IndexingSource,
    chunks: tuple[KnowledgeChunk, ...],
    blocks: tuple[NormalizedBlock, ...],
    embeddings: EmbeddingBatch,
) -> tuple[KnowledgePoint, ...]:
    blocks_by_id = {block.block_id: block for block in blocks}
    dense = _dense_embedding_map(embeddings.text_dense)
    sparse = _sparse_embedding_map(embeddings.text_sparse)
    visual = _dense_embedding_map(embeddings.multimodal_dense)
    if set(dense) != {chunk.chunk_id for chunk in chunks} or set(sparse) != set(dense):
        raise ValueError("embedding batch does not cover every chunk")

    points: list[KnowledgePoint] = []
    used_visual: set[UUID] = set()
    for chunk in chunks:
        related = tuple(blocks_by_id[block_id] for block_id in chunk.block_ids)
        if not related:
            raise ValueError("chunk does not reference a normalized block")
        primary = related[0]
        raw_block, redactions = _safe_raw_projection(primary.raw_block, covered_text=chunk.content)
        vectors: dict[str, tuple[float, ...] | SparseVectorValues] = {
            "text_dense": dense[chunk.chunk_id].values,
            "text_sparse": SparseVectorValues(
                indices=sparse[chunk.chunk_id].indices,
                values=sparse[chunk.chunk_id].values,
            ),
        }
        if len(related) == 1 and primary.block_id in visual:
            vectors["multimodal_dense"] = visual[primary.block_id].values
            used_visual.add(primary.block_id)
        points.append(
            KnowledgePoint(
                point_id=uuid5(source.version_id, f"qdrant:chunk:{chunk.chunk_id}"),
                vectors=vectors,
                payload=_payload(
                    source,
                    primary,
                    raw_block,
                    redactions,
                    point_kind=_point_kind(primary.type),
                    chunk=chunk,
                ),
            )
        )

    for block_id in sorted(set(visual) - used_visual, key=str):
        block = blocks_by_id.get(block_id)
        if block is None:
            raise ValueError("visual embedding references an unknown block")
        raw_block, redactions = _safe_raw_projection(block.raw_block, covered_text=block.text or "")
        points.append(
            KnowledgePoint(
                point_id=uuid5(source.version_id, f"qdrant:block:{block.block_id}"),
                vectors={"multimodal_dense": visual[block_id].values},
                payload=_payload(
                    source,
                    block,
                    raw_block,
                    redactions,
                    point_kind=_point_kind(block.type),
                ),
            )
        )
    return tuple(points)


def update_indexing_coverage(
    ledger: CoverageLedger, points: tuple[KnowledgePoint, ...]
) -> CoverageLedger:
    by_block: dict[UUID, list[KnowledgePoint]] = {}
    for point in points:
        for block_id in point.payload.block_ids:
            by_block.setdefault(block_id, []).append(point)
    entries = []
    for entry in ledger.entries:
        related = tuple(
            dict.fromkeys(
                point.point_id
                for block_id in entry.normalized_block_ids
                for point in by_block.get(block_id, ())
            )
        )
        if not related:
            if (
                "empty_source_text" in entry.warnings
                and not entry.chunk_ids
                and not entry.vector_names
                and not entry.asset_refs
            ):
                entries.append(entry.model_copy(update={"coverage_status": "complete"}))
                continue
            raise ValueError("Qdrant indexing coverage is incomplete")
        entries.append(entry.model_copy(update={"qdrant_point_ids": related}))
    return ledger.model_copy(update={"entries": tuple(entries)})


def _payload(
    source: IndexingSource,
    block: NormalizedBlock,
    raw_block: dict[str, object],
    redactions: tuple[dict[str, str], ...],
    *,
    point_kind: PointKind,
    chunk: KnowledgeChunk | None = None,
) -> KnowledgePayload:
    return KnowledgePayload(
        knowledge_base_id=source.knowledge_base_id,
        document_id=source.document_id,
        version_id=source.version_id,
        source_kind=source.source_kind,
        point_kind=point_kind,
        block_id=block.block_id,
        parent_block_id=block.parent_block_id,
        block_ids=chunk.block_ids if chunk else (block.block_id,),
        chunk_id=chunk.chunk_id if chunk else None,
        chunk_ordinal=chunk.ordinal if chunk else None,
        page_index=block.page_index,
        page_range=chunk.page_range if chunk else None,
        bbox=block.bbox,
        bbox_list=chunk.bbox_list if chunk else (),
        section_path=chunk.section_path if chunk else block.section_path,
        reading_order=block.reading_order,
        block_role=block.sub_type or block.type,
        content=chunk.content if chunk else block.text,
        text_format=(chunk.text_format if chunk else block.text_format),
        caption=block.captions,
        footnote=block.footnotes,
        source_filename=source.source_filename,
        source_mime_type=source.source_mime_type,
        source_sha256=source.source_sha256,
        asset_refs=tuple(item.relative_path for item in block.asset_refs),
        asset_sha256=tuple(item.sha256 for item in block.asset_refs),
        mineru_model=source.mineru_model,
        mineru_output_version=source.mineru_output_version,
        raw_block=raw_block,
        raw_block_sha256=block.raw_block_sha256,
        raw_redactions=redactions,
        created_at=source.created_at,
    )


def _dense_embedding_map(values: tuple[DenseEmbedding, ...]) -> dict[UUID, DenseEmbedding]:
    result: dict[UUID, DenseEmbedding] = {}
    for value in values:
        attribution_id = value.attribution_id
        if not isinstance(attribution_id, UUID) or attribution_id in result:
            raise ValueError("embedding attribution is missing or duplicated")
        result[attribution_id] = value
    return result


def _sparse_embedding_map(
    values: tuple[SparseEmbedding, ...],
) -> dict[UUID, SparseEmbedding]:
    result: dict[UUID, SparseEmbedding] = {}
    for value in values:
        attribution_id = value.attribution_id
        if not isinstance(attribution_id, UUID) or attribution_id in result:
            raise ValueError("embedding attribution is missing or duplicated")
        result[attribution_id] = value
    return result


def _point_kind(block_type: str) -> PointKind:
    return {
        "text": PointKind.TEXT_CHUNK,
        "paragraph": PointKind.TEXT_CHUNK,
        "title": PointKind.TEXT_CHUNK,
        "image": PointKind.IMAGE,
        "chart": PointKind.CHART,
        "table": PointKind.TABLE,
        "equation": PointKind.FORMULA,
        "formula": PointKind.FORMULA,
        "code": PointKind.CODE,
        "algorithm": PointKind.CODE,
        "caption": PointKind.AUXILIARY,
        "footnote": PointKind.AUXILIARY,
        "header": PointKind.AUXILIARY,
        "footer": PointKind.AUXILIARY,
        "page_number": PointKind.AUXILIARY,
        "aside": PointKind.AUXILIARY,
        "reference": PointKind.AUXILIARY,
    }.get(block_type, PointKind.UNKNOWN)


def _safe_raw_projection(
    raw: dict[str, object], *, covered_text: str
) -> tuple[dict[str, object], tuple[dict[str, str], ...]]:
    redactions: list[dict[str, str]] = []

    def visit(value: object, pointer: str, key: str = "") -> object:
        if key and _SENSITIVE_KEY.search(key):
            redactions.append(_redaction(pointer, value, "sensitive_key"))
            return None
        if isinstance(value, dict):
            result: dict[str, object] = {}
            for child_key, child in value.items():
                child_pointer = pointer + "/" + _escape(child_key)
                if _SENSITIVE_KEY.search(child_key):
                    redactions.append(_redaction(child_pointer, child, "sensitive_key"))
                    continue
                result[child_key] = visit(child, child_pointer, child_key)
            return result
        if isinstance(value, list):
            return [visit(child, f"{pointer}/{index}") for index, child in enumerate(value)]
        if isinstance(value, str):
            lowered = value.strip().lower()
            if (
                lowered.startswith(("http://", "https://", "data:"))
                or value.startswith(("/", "\\\\"))
                or _WINDOWS_PATH.match(value)
            ):
                redactions.append(_redaction(pointer, value, "unsafe_locator"))
                return {"external_ref_sha256": hashlib.sha256(value.encode()).hexdigest()}
            if _BASE64_BLOB.fullmatch(value.strip()):
                redactions.append(_redaction(pointer, value, "binary_blob"))
                return {"external_ref_sha256": hashlib.sha256(value.encode()).hexdigest()}
            if len(value.encode()) > _MAX_RAW_STRING_BYTES:
                if value not in covered_text:
                    raise ValueError("oversized raw text lacks searchable text coverage")
                redactions.append(_redaction(pointer, value, "externalized_covered_text"))
                return {"external_ref_sha256": hashlib.sha256(value.encode()).hexdigest()}
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        raise ValueError("raw block contains a non-JSON value")

    projected = visit(raw, "")
    if not isinstance(projected, dict):
        raise TypeError("raw block projection must remain an object")
    return projected, tuple(redactions)


def _redaction(pointer: str, value: object, reason: str) -> dict[str, str]:
    return {"pointer": pointer or "/", "reason": reason, "sha256": _digest(value)}


def _digest(value: object) -> str:
    encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()
    return hashlib.sha256(encoded).hexdigest()


def _escape(value: str) -> str:
    return value.replace("~", "~0").replace("/", "~1")


def _verify_written_points(
    version_id: UUID,
    points: tuple[KnowledgePoint, ...],
    verification: PointVerification,
) -> None:
    expected_ids = tuple(point.point_id for point in points)
    if verification.verified_ids != expected_ids:
        raise ValueError("Qdrant verification returned unexpected point IDs")
    for point in points:
        if verification.version_ids.get(point.point_id) != version_id:
            raise ValueError("Qdrant verification crossed a version boundary")
        if verification.vector_names.get(point.point_id) != frozenset(point.vectors):
            raise ValueError("Qdrant verification found incomplete named vectors")
