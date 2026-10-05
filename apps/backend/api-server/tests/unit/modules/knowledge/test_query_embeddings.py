import asyncio
from hashlib import sha256

import pytest

from src.modules.knowledge.composition import DenseEmbedding, SparseEmbedding
from src.modules.knowledge.exceptions import KnowledgeSearchFailure
from src.modules.knowledge.retrieval.query_embeddings import create_query_embeddings


def dense(model: str, dimensions: int) -> DenseEmbedding:
    return DenseEmbedding(
        model=model,
        dimensions=dimensions,
        input_sha256=sha256(b"synthetic bridge").hexdigest(),
        values=(0.1,) * dimensions,
    )


def sparse() -> SparseEmbedding:
    return SparseEmbedding(
        model="Qdrant/bm25",
        tokenizer_version="synthetic",
        input_sha256=sha256(b"synthetic bridge").hexdigest(),
        indices=(1,),
        values=(0.5,),
    )


class _Port:
    def __init__(self, result: DenseEmbedding | SparseEmbedding | Exception) -> None:
        self.result = result
        self.cancelled = False

    async def embed_query(self, query: str) -> DenseEmbedding | SparseEmbedding:
        assert query == "synthetic bridge"
        if isinstance(self.result, Exception):
            raise self.result
        return self.result

    async def embed_text_query(self, query: str) -> DenseEmbedding | SparseEmbedding:
        return await self.embed_query(query)


@pytest.mark.asyncio
async def test_query_bundle_preserves_three_index_contracts() -> None:
    result = await create_query_embeddings(
        _Port(dense("text-embedding-3-small", 1536)),
        _Port(sparse()),
        _Port(dense("google/gemini-embedding-2", 768)),
        "synthetic bridge",
        timeout_seconds=2,
    )
    assert result.text_dense.dimensions == 1536
    assert result.text_sparse.model == "Qdrant/bm25"
    assert result.multimodal_dense.dimensions == 768


@pytest.mark.asyncio
async def test_failure_cancels_siblings_and_hides_provider_exception() -> None:
    class SlowPort(_Port):
        async def embed_query(self, query: str) -> DenseEmbedding | SparseEmbedding:
            try:
                await asyncio.sleep(20)
            except asyncio.CancelledError:
                self.cancelled = True
                raise
            return await super().embed_query(query)

    slow = SlowPort(sparse())
    with pytest.raises(KnowledgeSearchFailure) as failure:
        await create_query_embeddings(
            _Port(ValueError("private provider body")),
            slow,
            _Port(dense("google/gemini-embedding-2", 768)),
            "synthetic bridge",
            timeout_seconds=2,
        )
    assert failure.value.details == {"code": "embedding_unavailable"}
    assert "private provider body" not in str(failure.value)
    assert slow.cancelled
