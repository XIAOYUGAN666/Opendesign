from __future__ import annotations

import hashlib
from pathlib import Path
from uuid import UUID

import pytest

from src.modules.knowledge.composition import (
    DenseEmbedding,
    MultimodalEmbeddingInput,
    SparseEmbedding,
    TextEmbeddingInput,
)
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunker, update_chunk_coverage
from src.modules.knowledge.ingestion.stages.coverage import build_initial_coverage
from src.modules.knowledge.ingestion.stages.embed import (
    EmbeddingBatch,
    EmbeddingRecoveryCache,
    EmbeddingStage,
    update_embedding_coverage,
)
from src.modules.knowledge.ingestion.stages.normalize import (
    AssetReference,
    NormalizedBlock,
    TextFormat,
)


def _batch() -> EmbeddingBatch:
    return EmbeddingBatch(
        text_dense=(
            DenseEmbedding(
                attribution_id=UUID(int=1),
                model="text-embedding-3-small",
                dimensions=3,
                input_sha256="a" * 64,
                values=(1.0, 2.0, 3.0),
            ),
        ),
        text_sparse=(
            SparseEmbedding(
                attribution_id=UUID(int=1),
                model="Qdrant/bm25",
                tokenizer_version="fastembed-0.8.0",
                input_sha256="a" * 64,
                indices=(1, 3),
                values=(0.5, 1.0),
            ),
        ),
    )


def test_recovery_cache_is_atomic_private_hashed_and_reusable(tmp_path: Path) -> None:
    cache = EmbeddingRecoveryCache(tmp_path / "knowledge")
    job_id = UUID(int=9)
    record = cache.write(job_id, "batch-0", _batch())

    assert record.path.parent.name == "embedding-batches"
    assert record.path.name == "batch-0.json"
    assert len(record.sha256) == 64
    assert not list(record.path.parent.glob("*.partial"))
    assert cache.load(record) == _batch()
    assert cache.write(job_id, "batch-0", _batch()) == record
    assert cache.discover(job_id, "batch-0") == record


def test_recovery_cache_discovery_returns_none_without_complete_batch(tmp_path: Path) -> None:
    cache = EmbeddingRecoveryCache(tmp_path / "knowledge")

    assert cache.discover(UUID(int=9), "batch-0") is None


def test_recovery_cache_rejects_corruption(tmp_path: Path) -> None:
    cache = EmbeddingRecoveryCache(tmp_path / "knowledge")
    record = cache.write(UUID(int=10), "batch-0", _batch())
    record.path.chmod(0o600)
    record.path.write_bytes(record.path.read_bytes() + b"corrupt")
    with pytest.raises(ValueError, match="integrity"):
        cache.load(record)


class _TextPort:
    def __init__(self) -> None:
        self.calls = 0

    async def embed_documents(self, inputs: tuple[TextEmbeddingInput, ...]):
        self.calls += 1
        return tuple(
            DenseEmbedding(
                attribution_id=item.attribution_id,
                model="text-embedding-3-small",
                dimensions=3,
                input_sha256=item.input_sha256,
                values=(1.0, 2.0, 3.0),
            )
            for item in inputs
        )


class _SparsePort:
    def __init__(self) -> None:
        self.calls = 0

    async def embed_documents(self, inputs: tuple[str, ...]):
        self.calls += 1
        return tuple(
            SparseEmbedding(
                model="Qdrant/bm25",
                tokenizer_version="fastembed-0.8.0",
                input_sha256="0" * 64,
                indices=(1,),
                values=(1.0,),
            )
            for _ in inputs
        )


class _VisualPort:
    def __init__(self) -> None:
        self.calls = 0
        self.inputs: tuple[MultimodalEmbeddingInput, ...] = ()

    async def embed_assets(self, inputs: tuple[MultimodalEmbeddingInput, ...]):
        self.calls += 1
        self.inputs = inputs
        return tuple(
            DenseEmbedding(
                attribution_id=item.attribution_id,
                model="google/gemini-embedding-2",
                dimensions=3,
                input_sha256=item.input_sha256,
                values=(3.0, 2.0, 1.0),
            )
            for item in inputs
        )


@pytest.mark.asyncio
async def test_pure_image_uses_no_text_embedding_request(tmp_path: Path) -> None:
    block = _normalized_blocks()[1].model_copy(
        update={"text": None, "text_format": None, "section_path": ()}
    )
    text, sparse, visual = _TextPort(), _SparsePort(), _VisualPort()
    stage = EmbeddingStage(
        text,
        sparse,
        visual,
        EmbeddingRecoveryCache(tmp_path / "knowledge"),
        asset_loader=lambda block: (b"png", "image/png"),
    )
    chunks = KnowledgeChunker(UUID(int=20)).chunk((block,))
    assert chunks == ()
    result = await stage.embed(UUID(int=30), "image-only", chunks, (block,))
    assert text.calls == sparse.calls == 0
    assert visual.calls == 1 and visual.inputs[0].text is None
    assert result.batch.text_dense == result.batch.text_sparse == ()


def _normalized_blocks() -> tuple[NormalizedBlock, ...]:
    return (
        NormalizedBlock(
            block_id=UUID(int=1),
            source_format="content_list",
            source_pointer="/segment/content_list.json/0",
            type="text",
            page_index=0,
            section_path=("Loads",),
            reading_order=0,
            text="steel beam",
            text_format=TextFormat.PLAIN,
            raw_block={"type": "text", "text": "steel beam"},
            raw_block_sha256="1" * 64,
        ),
        NormalizedBlock(
            block_id=UUID(int=2),
            source_format="content_list",
            source_pointer="/segment/content_list.json/1",
            type="image",
            page_index=0,
            section_path=("Loads",),
            reading_order=1,
            text="beam diagram",
            text_format=TextFormat.PLAIN,
            asset_refs=(
                AssetReference(
                    relative_path="assets/beam.png",
                    size_bytes=3,
                    sha256=hashlib.sha256(b"png").hexdigest(),
                ),
            ),
            raw_block={"type": "image", "text": "beam diagram"},
            raw_block_sha256="2" * 64,
        ),
    )


@pytest.mark.asyncio
async def test_embedding_stage_persists_then_reuses_exact_verified_batch(tmp_path: Path) -> None:
    blocks = _normalized_blocks()
    chunks = KnowledgeChunker(UUID(int=20)).chunk(blocks)
    text, sparse, visual = _TextPort(), _SparsePort(), _VisualPort()
    stage = EmbeddingStage(
        text,
        sparse,
        visual,
        EmbeddingRecoveryCache(tmp_path / "knowledge"),
        asset_loader=lambda block: (b"png", "image/png"),
    )

    first = await stage.embed(UUID(int=30), "batch-0", chunks, blocks)
    second = await stage.embed(UUID(int=30), "batch-0", chunks, blocks, cached=first.cache_record)

    assert second.batch == first.batch
    assert (text.calls, sparse.calls, visual.calls) == (1, 1, 1)
    assert len(visual.inputs) == 1
    assert visual.inputs[0].attribution_id == UUID(int=2)
    assert "assets/beam.png" not in (visual.inputs[0].text or "")
    ledger = update_chunk_coverage(build_initial_coverage(blocks), blocks, chunks)
    embedded = update_embedding_coverage(ledger, chunks, blocks, first.batch)
    assert embedded.entries[0].vector_names == ("text_dense", "text_sparse")
    assert embedded.entries[1].vector_names == (
        "text_dense",
        "text_sparse",
        "multimodal_dense",
    )
