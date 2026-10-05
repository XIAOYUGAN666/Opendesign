from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pytest

from src.modules.knowledge.integrations.openai_embeddings import FastEmbedBM25


@dataclass
class _SparseRow:
    indices: np.ndarray
    values: np.ndarray


class _FakeSparse:
    def embed(self, values: tuple[str, ...]):
        assert values == ("steel beam",)
        return iter([_SparseRow(np.array([9, 2]), np.array([0.5, 1.5]))])

    def query_embed(self, value: str):
        assert value == "steel beam"
        return iter([_SparseRow(np.array([9, 2]), np.array([0.5, 1.5]))])


@pytest.mark.asyncio
async def test_sparse_embedding_runs_and_canonicalizes_sorted_indices() -> None:
    client = FastEmbedBM25(model=_FakeSparse())
    rows = await client.embed_documents(("steel beam",))
    assert rows[0].indices == (2, 9)
    assert rows[0].values == (1.5, 0.5)
    assert rows[0].model == "Qdrant/bm25"
    assert rows[0].tokenizer_version


@pytest.mark.asyncio
async def test_sparse_rejects_duplicate_indices() -> None:
    model = _FakeSparse()
    model.embed = lambda _: iter([_SparseRow(np.array([2, 2]), np.array([1.0, 2.0]))])  # type: ignore[method-assign]
    with pytest.raises(ValueError):
        await FastEmbedBM25(model=model).embed_documents(("safe",))


@pytest.mark.asyncio
async def test_sparse_query_uses_distinct_query_encoder_and_canonicalizes() -> None:
    result = await FastEmbedBM25(model=_FakeSparse()).embed_query("steel beam")
    assert result.model == "Qdrant/bm25"
    assert result.indices == (2, 9)
    assert result.values == (1.5, 0.5)
