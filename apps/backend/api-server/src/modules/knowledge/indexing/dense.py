from __future__ import annotations

from collections.abc import Iterator
from math import isfinite
from typing import Protocol

from qdrant_client import models

from src.modules.knowledge.composition import EmbeddingBatch, EmbeddingInput, RequestGuard
from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.indexing.profile import DenseEncoding
from src.modules.knowledge.indexing.projection import ProjectedPoint
from src.modules.knowledge.indexing.qdrant import DENSE_VECTOR
from src.modules.knowledge.integrations.qdrant import QdrantIntegrationError


class DenseProvider(Protocol):
    async def embed_dense(
        self,
        items: tuple[EmbeddingInput, ...],
        *,
        encoding: DenseEncoding,
        query: bool,
        guard: RequestGuard | None = None,
    ) -> EmbeddingBatch: ...


async def embed_points(
    provider: DenseProvider,
    encoding: DenseEncoding,
    points: tuple[ProjectedPoint, ...],
    *,
    guard: RequestGuard | None = None,
) -> tuple[models.PointStruct, ...]:
    def inputs() -> Iterator[EmbeddingInput]:
        for point in points:
            if point.embed_content is not None:
                yield EmbeddingInput(f"{point.id}:body", text=point.embed_content)
                if point.embed_title is not None:
                    yield EmbeddingInput(f"{point.id}:title", text=point.embed_title)

    requested = tuple(inputs())
    vectors: dict[str, tuple[float, ...]] = {}
    if requested:
        result = await provider.embed_dense(requested, encoding=encoding, query=False, guard=guard)
        vectors = result.vectors
        for item in requested:
            vector = vectors.get(item.id)
            if (
                vector is None
                or len(vector) != encoding.dimensions
                or not all(isfinite(value) for value in vector)
            ):
                raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_WRITE_FAILED)

    output = []
    for point in points:
        body = vectors.get(f"{point.id}:body")
        title = vectors.get(f"{point.id}:title")
        named_vectors: dict[str, models.Vector] = {}
        if body is not None:
            named_vectors[DENSE_VECTOR] = (
                [a * 0.9 + b * 0.1 for a, b in zip(body, title, strict=True)]
                if title
                else list(body)
            )
        output.append(
            models.PointStruct(id=str(point.id), vector=named_vectors, payload=point.payload)
        )
    return tuple(output)
