from __future__ import annotations

import asyncio
import hashlib

from pydantic import BaseModel, ConfigDict, model_validator

from src.modules.knowledge.composition import (
    DenseEmbedding,
    MultimodalEmbeddingPort,
    SparseEmbedding,
    SparseEmbeddingPort,
    TextEmbeddingPort,
)
from src.modules.knowledge.exceptions import KnowledgeSearchFailure


class QueryEmbeddingBundle(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    text_dense: DenseEmbedding
    text_sparse: SparseEmbedding
    multimodal_dense: DenseEmbedding

    @model_validator(mode="after")
    def index_contracts_match(self) -> QueryEmbeddingBundle:
        if (
            self.text_dense.model != "text-embedding-3-small"
            or self.text_dense.dimensions != 1536
            or self.text_sparse.model != "Qdrant/bm25"
            or self.multimodal_dense.model != "google/gemini-embedding-2"
            or self.multimodal_dense.dimensions != 768
            or len(
                {
                    self.text_dense.input_sha256,
                    self.text_sparse.input_sha256,
                    self.multimodal_dense.input_sha256,
                }
            )
            != 1
        ):
            raise ValueError("query vectors do not match the published index")
        return self


async def create_query_embeddings(
    text: TextEmbeddingPort,
    sparse: SparseEmbeddingPort,
    multimodal: MultimodalEmbeddingPort,
    query: str,
    *,
    timeout_seconds: float,
) -> QueryEmbeddingBundle:
    """Run independent query encoders concurrently, cancelling siblings on failure."""

    if not query.strip() or timeout_seconds <= 0:
        raise KnowledgeSearchFailure("embedding_unavailable")
    try:
        async with asyncio.timeout(timeout_seconds):
            async with asyncio.TaskGroup() as group:
                text_task = group.create_task(text.embed_query(query))
                sparse_task = group.create_task(sparse.embed_query(query))
                multimodal_task = group.create_task(multimodal.embed_text_query(query))
        expected_hash = hashlib.sha256(query.encode("utf-8")).hexdigest()
        bundle = QueryEmbeddingBundle(
            text_dense=text_task.result(),
            text_sparse=sparse_task.result(),
            multimodal_dense=multimodal_task.result(),
        )
        if bundle.text_dense.input_sha256 != expected_hash:
            raise ValueError("query hash mismatch")
        return bundle
    except TimeoutError:
        raise KnowledgeSearchFailure("request_timeout") from None
    except Exception:  # noqa: BLE001 -- provider errors and vectors stay private.
        raise KnowledgeSearchFailure("embedding_unavailable") from None
