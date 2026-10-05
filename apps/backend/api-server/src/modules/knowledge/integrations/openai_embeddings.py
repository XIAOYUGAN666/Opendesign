from __future__ import annotations

import asyncio
import hashlib
import math
from importlib.metadata import version
from typing import Any

from langchain_openai import OpenAIEmbeddings
from pydantic import SecretStr

from src.modules.knowledge.composition import (
    DenseEmbedding,
    SparseEmbedding,
    TextEmbeddingInput,
)
from src.modules.knowledge.enums import KnowledgeErrorCategory


class OpenAIEmbeddingError(RuntimeError):
    def __init__(self, category: KnowledgeErrorCategory) -> None:
        self.category = category
        super().__init__(category.value)


class OpenAITextEmbeddings:
    def __init__(
        self,
        api_key: SecretStr | str,
        *,
        dimensions: int = 1536,
        batch_size: int = 100,
        client: Any | None = None,
    ) -> None:
        if dimensions < 1 or batch_size < 1:
            raise ValueError("embedding budgets must be positive")
        self.model = "text-embedding-3-small"
        self.dimensions = dimensions
        self.batch_size = batch_size
        self.client = client or OpenAIEmbeddings(
            api_key=api_key if isinstance(api_key, SecretStr) else SecretStr(api_key),
            base_url="https://api.openai.com/v1",
            model=self.model,
            dimensions=dimensions,
            max_retries=0,
            timeout=60,
            check_embedding_ctx_length=False,
        )

    async def embed_documents(
        self, inputs: tuple[TextEmbeddingInput, ...]
    ) -> tuple[DenseEmbedding, ...]:
        output: list[DenseEmbedding] = []
        for offset in range(0, len(inputs), self.batch_size):
            batch = inputs[offset : offset + self.batch_size]
            try:
                vectors = await self.client.aembed_documents([item.content for item in batch])
                if len(vectors) != len(batch):
                    raise ValueError("partial embedding batch")
                for item, vector in zip(batch, vectors, strict=True):
                    values = _finite_vector(vector, self.dimensions)
                    output.append(
                        DenseEmbedding(
                            attribution_id=item.attribution_id,
                            model=self.model,
                            dimensions=self.dimensions,
                            input_sha256=item.input_sha256,
                            values=values,
                        )
                    )
            except OpenAIEmbeddingError:
                raise
            except Exception as error:  # noqa: BLE001 -- provider errors are mapped without text.
                raise OpenAIEmbeddingError(_openai_category(error)) from None
        return tuple(output)

    async def embed_query(self, query: str) -> DenseEmbedding:
        try:
            vector = await self.client.aembed_query(query)
            return DenseEmbedding(
                model=self.model,
                dimensions=self.dimensions,
                input_sha256=hashlib.sha256(query.encode("utf-8")).hexdigest(),
                values=_finite_vector(vector, self.dimensions),
            )
        except Exception as error:  # noqa: BLE001 -- no provider body escapes.
            raise OpenAIEmbeddingError(_openai_category(error)) from None


class FastEmbedBM25:
    def __init__(self, *, model: Any | None = None, cache_dir: str | None = None) -> None:
        if model is None:
            from fastembed import SparseTextEmbedding

            model = SparseTextEmbedding(model_name="Qdrant/bm25", cache_dir=cache_dir)
        self.model = model
        self.model_name = "Qdrant/bm25"
        self.tokenizer_version = "fastembed-" + version("fastembed")

    async def embed_documents(self, inputs: tuple[str, ...]) -> tuple[SparseEmbedding, ...]:
        rows = await asyncio.to_thread(lambda: list(self.model.embed(inputs)))
        if len(rows) != len(inputs):
            raise ValueError("partial sparse embedding batch")
        output: list[SparseEmbedding] = []
        for content, row in zip(inputs, rows, strict=True):
            indices = tuple(int(value) for value in row.indices.tolist())
            values = tuple(float(value) for value in row.values.tolist())
            if len(set(indices)) != len(indices) or any(value < 0 for value in indices):
                raise ValueError("invalid sparse indices")
            if len(indices) != len(values) or not all(math.isfinite(value) for value in values):
                raise ValueError("invalid sparse values")
            ordered = sorted(zip(indices, values, strict=True))
            output.append(
                SparseEmbedding(
                    model=self.model_name,
                    tokenizer_version=self.tokenizer_version,
                    input_sha256=hashlib.sha256(content.encode()).hexdigest(),
                    indices=tuple(item[0] for item in ordered),
                    values=tuple(item[1] for item in ordered),
                )
            )
        return tuple(output)

    async def embed_query(self, query: str) -> SparseEmbedding:
        rows = await asyncio.to_thread(lambda: list(self.model.query_embed(query)))
        if len(rows) != 1:
            raise ValueError("sparse query must return one vector")
        row = rows[0]
        indices = tuple(int(value) for value in row.indices.tolist())
        values = tuple(float(value) for value in row.values.tolist())
        if (
            not indices
            or len(indices) != len(values)
            or len(set(indices)) != len(indices)
            or any(index < 0 for index in indices)
            or not all(math.isfinite(value) for value in values)
        ):
            raise ValueError("invalid sparse query vector")
        ordered = sorted(zip(indices, values, strict=True))
        return SparseEmbedding(
            model=self.model_name,
            tokenizer_version=self.tokenizer_version,
            input_sha256=hashlib.sha256(query.encode("utf-8")).hexdigest(),
            indices=tuple(item[0] for item in ordered),
            values=tuple(item[1] for item in ordered),
        )


def _finite_vector(value: object, dimensions: int) -> tuple[float, ...]:
    if not isinstance(value, (list, tuple)) or len(value) != dimensions:
        raise ValueError("dense vector dimensions do not match")
    result = tuple(float(item) for item in value)
    if not all(math.isfinite(item) for item in result):
        raise ValueError("dense vector is not finite")
    return result


def _openai_category(error: Exception) -> KnowledgeErrorCategory:
    status = getattr(error, "status_code", None)
    if status in {401, 403}:
        return KnowledgeErrorCategory.OPENAI_AUTH_FAILED
    if status == 429:
        return KnowledgeErrorCategory.OPENAI_RATE_LIMITED
    return KnowledgeErrorCategory.OPENAI_UNAVAILABLE
