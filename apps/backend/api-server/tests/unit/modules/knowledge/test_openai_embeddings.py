from __future__ import annotations

from hashlib import sha256

import pytest

from src.modules.knowledge.composition import TextEmbeddingInput
from src.modules.knowledge.integrations.openai_embeddings import (
    OpenAIEmbeddingError,
    OpenAITextEmbeddings,
)


class _FakeOpenAI:
    def __init__(self, rows: list[list[float]]) -> None:
        self.rows = rows
        self.calls: list[list[str]] = []

    async def aembed_documents(self, values: list[str]) -> list[list[float]]:
        self.calls.append(values)
        return self.rows[: len(values)]

    async def aembed_query(self, value: str) -> list[float]:
        self.calls.append([value])
        return self.rows[0]


@pytest.mark.asyncio
async def test_openai_batches_only_content_and_preserves_order_and_hash() -> None:
    fake = _FakeOpenAI([[float(index)] * 3 for index in range(3)])
    client = OpenAITextEmbeddings("secret", dimensions=3, batch_size=2, client=fake)
    inputs = tuple(TextEmbeddingInput.from_content(value) for value in ("a", "b", "c"))

    rows = await client.embed_documents(inputs)

    assert fake.calls == [["a", "b"], ["c"]]
    assert [row.input_sha256 for row in rows] == [sha256(x.encode()).hexdigest() for x in "abc"]
    assert [row.values[0] for row in rows] == [0.0, 1.0, 0.0]
    assert all(row.model == "text-embedding-3-small" and row.dimensions == 3 for row in rows)


@pytest.mark.asyncio
@pytest.mark.parametrize("rows", [[[1.0, 2.0]], [[float("nan")] * 3], []])
async def test_openai_rejects_wrong_partial_or_nonfinite_vectors(rows: list[list[float]]) -> None:
    client = OpenAITextEmbeddings("secret", dimensions=3, client=_FakeOpenAI(rows))
    with pytest.raises(OpenAIEmbeddingError):
        await client.embed_documents((TextEmbeddingInput.from_content("safe"),))


@pytest.mark.asyncio
async def test_query_uses_same_openai_model_and_exact_dimension() -> None:
    fake = _FakeOpenAI([[1.0, 2.0, 3.0]])
    client = OpenAITextEmbeddings("secret", dimensions=3, client=fake)
    result = await client.embed_query("synthetic bridge")
    assert fake.calls == [["synthetic bridge"]]
    assert result.model == "text-embedding-3-small"
    assert result.values == (1.0, 2.0, 3.0)
