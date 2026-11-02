from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from uuid import UUID

import pytest

from src.modules.knowledge.composition import DenseEmbedding, SparseEmbedding
from src.modules.knowledge.enums import PointKind, SourceKind
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunk, update_chunk_coverage
from src.modules.knowledge.ingestion.stages.coverage import build_initial_coverage
from src.modules.knowledge.ingestion.stages.embed import EmbeddingBatch
from src.modules.knowledge.ingestion.stages.indexing import (
    IndexingSource,
    KnowledgeIndexingStage,
    build_knowledge_points,
    update_indexing_coverage,
)
from src.modules.knowledge.ingestion.stages.normalize import (
    AssetReference,
    NormalizedBlock,
    TextFormat,
)
from src.modules.knowledge.integrations.qdrant import PointVerification


def _block(
    ordinal: int,
    kind: str,
    *,
    text: str = "searchable",
    raw: dict[str, object] | None = None,
    visual: bool = False,
) -> NormalizedBlock:
    return NormalizedBlock(
        block_id=UUID(int=100 + ordinal),
        source_format="content_list_v2",
        source_pointer=f"/segment/content/{ordinal}",
        type=kind,
        page_index=ordinal,
        reading_order=ordinal,
        text=text,
        text_format=TextFormat.PLAIN,
        asset_refs=(
            AssetReference(relative_path=f"assets/{ordinal}.png", size_bytes=1, sha256="a" * 64),
        )
        if visual
        else (),
        raw_block=raw or {"type": kind, "text": text},
        raw_block_sha256=hashlib.sha256(str(ordinal).encode()).hexdigest(),
    )


def _chunk(ordinal: int, block: NormalizedBlock) -> KnowledgeChunk:
    return KnowledgeChunk(
        chunk_id=UUID(int=1000 + ordinal),
        block_ids=(block.block_id,),
        ordinal=ordinal,
        page_range=(ordinal, ordinal),
        content=block.text or "searchable",
        text_format=TextFormat.PLAIN,
        token_count=1,
    )


def _batch(
    chunks: tuple[KnowledgeChunk, ...], blocks: tuple[NormalizedBlock, ...]
) -> EmbeddingBatch:
    return EmbeddingBatch(
        text_dense=tuple(
            DenseEmbedding(
                attribution_id=chunk.chunk_id,
                model="text-embedding-3-small",
                dimensions=1536,
                input_sha256="b" * 64,
                values=(1.0,) + (0.0,) * 1535,
            )
            for chunk in chunks
        ),
        text_sparse=tuple(
            SparseEmbedding(
                attribution_id=chunk.chunk_id,
                model="Qdrant/bm25",
                tokenizer_version="test",
                input_sha256="b" * 64,
                indices=(1,),
                values=(1.0,),
            )
            for chunk in chunks
        ),
        multimodal_dense=tuple(
            DenseEmbedding(
                attribution_id=block.block_id,
                model="google/gemini-embedding-2",
                dimensions=768,
                input_sha256="c" * 64,
                values=(1.0,) + (0.0,) * 767,
            )
            for block in blocks
            if block.asset_refs
        ),
    )


def _source() -> IndexingSource:
    return IndexingSource(
        knowledge_base_id=UUID(int=1),
        document_id=UUID(int=2),
        version_id=UUID(int=3),
        source_kind=SourceKind.LOCAL_FILE,
        source_filename="safe.pdf",
        source_mime_type="application/pdf",
        source_sha256="d" * 64,
        created_at=datetime(2026, 9, 12, tzinfo=UTC),
    )


def test_builds_deterministic_allowlisted_points_for_all_point_kinds() -> None:
    kinds = ("text", "image", "chart", "table", "formula", "code", "caption", "page_footnote")
    blocks = tuple(
        _block(index, kind, visual=kind in {"image", "chart", "table", "formula"})
        for index, kind in enumerate(kinds)
    )
    chunks = tuple(_chunk(index, block) for index, block in enumerate(blocks))

    first = build_knowledge_points(_source(), chunks, blocks, _batch(chunks, blocks))
    second = build_knowledge_points(_source(), chunks, blocks, _batch(chunks, blocks))

    assert [point.point_id for point in first] == [point.point_id for point in second]
    assert {point.payload.point_kind for point in first} == set(PointKind)
    assert all(set(point.vectors) >= {"text_dense", "text_sparse"} for point in first)
    visual = [
        point
        for point in first
        if point.payload.point_kind
        in {PointKind.IMAGE, PointKind.CHART, PointKind.TABLE, PointKind.FORMULA}
    ]
    assert all("multimodal_dense" in point.vectors for point in visual)
    assert all(
        set(point.payload.model_dump()) <= set(type(point.payload).model_fields) for point in first
    )


def test_indexing_coverage_keeps_exactly_empty_source_text_without_fabricating_point() -> None:
    empty = _block(0, "text", text="", raw={"type": "text", "text": ""})
    content = _block(1, "text", text="searchable clause")
    chunks = (_chunk(0, content),)
    points = build_knowledge_points(
        _source(), chunks, (empty, content), _batch(chunks, (empty, content))
    )
    ledger = update_chunk_coverage(
        build_initial_coverage((empty, content)), (empty, content), chunks
    )
    indexed = update_indexing_coverage(ledger, points)
    assert indexed.entries[0].warnings == ("empty_source_text",)
    assert indexed.entries[0].qdrant_point_ids == ()
    assert indexed.entries[0].coverage_status == "complete"
    assert indexed.entries[1].qdrant_point_ids == (points[0].point_id,)


def test_externalizes_unsafe_and_oversized_raw_leaves_only_when_text_is_covered() -> None:
    oversized = "covered " * 10_000
    block = _block(
        0,
        "text",
        text=oversized,
        raw={
            "text": oversized,
            "img_path": "C:\\private\\page.png",
            "api_token": "secret",
        },
    )
    chunk = _chunk(0, block).model_copy(update={"content": oversized, "token_count": 10_000})
    point = build_knowledge_points(_source(), (chunk,), (block,), _batch((chunk,), (block,)))[0]

    assert point.payload.content == oversized
    assert "covered" not in str(point.payload.raw_block)
    assert len(point.payload.raw_redactions) == 3
    assert {item["reason"] for item in point.payload.raw_redactions} == {
        "externalized_covered_text",
        "unsafe_locator",
        "sensitive_key",
    }

    missing = chunk.model_copy(update={"content": "different"})
    with pytest.raises(ValueError, match="searchable text coverage"):
        build_knowledge_points(_source(), (missing,), (block,), _batch((missing,), (block,)))


class _Store:
    def __init__(self) -> None:
        self.points = ()

    async def ensure_schema(self) -> None:
        return None

    async def upsert_points(self, knowledge_base_id, points) -> None:
        self.points = points

    async def verify_points(self, knowledge_base_id, point_ids):
        return PointVerification(
            verified_ids=point_ids,
            vector_names={point.point_id: frozenset(point.vectors) for point in self.points},
            version_ids={point.point_id: point.payload.version_id for point in self.points},
        )


@pytest.mark.asyncio
async def test_stage_waits_for_write_and_verifies_version_and_required_slots() -> None:
    block = _block(0, "table", visual=True)
    chunk = _chunk(0, block)
    store = _Store()
    stage = KnowledgeIndexingStage(store)

    result = await stage.index(_source(), (chunk,), (block,), _batch((chunk,), (block,)))

    assert result.verification.verified_ids == (result.points[0].point_id,)
    assert result.points[0].payload.version_id == UUID(int=3)
