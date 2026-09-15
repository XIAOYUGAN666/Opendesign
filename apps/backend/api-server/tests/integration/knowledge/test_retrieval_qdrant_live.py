"""Opt-in retrieval characterization against an isolated Qdrant collection."""

from __future__ import annotations

import os
from hashlib import sha256
from uuid import uuid4

import pytest
from qdrant_client import AsyncQdrantClient, models

from src.modules.knowledge.composition import DenseEmbedding, SparseEmbedding
from src.modules.knowledge.integrations.qdrant import (
    KnowledgeVectorSearch,
    QdrantKnowledgeStore,
)
from src.modules.knowledge.retrieval.query_embeddings import QueryEmbeddingBundle
from tests.evaluation.knowledge_retrieval.harness import ABLATION_GRID

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_KNOWLEDGE_RETRIEVAL_QDRANT_LIVE") != "1",
    reason="set RUN_KNOWLEDGE_RETRIEVAL_QDRANT_LIVE=1 for isolated Qdrant retrieval",
)


def _bundle() -> QueryEmbeddingBundle:
    query_hash = sha256(b"synthetic bridge").hexdigest()
    return QueryEmbeddingBundle(
        text_dense=DenseEmbedding(
            model="text-embedding-3-small",
            dimensions=1536,
            input_sha256=query_hash,
            values=(1.0,) + (0.0,) * 1535,
        ),
        text_sparse=SparseEmbedding(
            model="Qdrant/bm25",
            tokenizer_version="synthetic",
            input_sha256=query_hash,
            indices=(7,),
            values=(1.0,),
        ),
        multimodal_dense=DenseEmbedding(
            model="google/gemini-embedding-2",
            dimensions=768,
            input_sha256=query_hash,
            values=(1.0,) + (0.0,) * 767,
        ),
    )


@pytest.mark.asyncio
async def test_real_qdrant_batch_rrf_provenance_and_exact_scope() -> None:
    url = os.getenv("QDRANT_URL", "http://127.0.0.1:6333")
    collection = "knowledge_retrieval_contract_" + uuid4().hex
    client = AsyncQdrantClient(url=url, timeout=45)
    store = QdrantKnowledgeStore(client, collection_name=collection)
    base, other_base, version, other_version, doc = (uuid4() for _ in range(5))
    target, other, out_of_scope = (uuid4() for _ in range(3))
    payload = lambda base_id, version_id: {
        "knowledge_base_id": str(base_id),
        "document_id": str(doc),
        "version_id": str(version_id),
        "point_kind": "text_chunk",
        "page_index": 0,
        "content": "synthetic bridge span",
    }
    points = [
        models.PointStruct(
            id=target,
            vector={
                "text_dense": [1.0] + [0.0] * 1535,
                "text_sparse": models.SparseVector(indices=[7], values=[1.0]),
                "multimodal_dense": [1.0] + [0.0] * 767,
            },
            payload=payload(base, version),
        ),
        models.PointStruct(
            id=other,
            vector={"text_dense": [0.1, 1.0] + [0.0] * 1534},
            payload=payload(base, version),
        ),
        models.PointStruct(
            id=out_of_scope,
            vector={
                "text_dense": [1.0] + [0.0] * 1535,
                "text_sparse": models.SparseVector(indices=[7], values=[1.0]),
                "multimodal_dense": [1.0] + [0.0] * 767,
            },
            payload=payload(other_base, other_version),
        ),
    ]
    try:
        await store.ensure_schema()
        await client.upsert(collection, points=points, wait=True)
        await store.verify_search_schema()
        result = await store.search(
            KnowledgeVectorSearch(
                knowledge_base_ids=(base,),
                version_ids=(version,),
                embeddings=_bundle(),
                branch_limit=8,
                final_limit=2,
            )
        )
        assert result
        assert result[0].point_id == target
        assert set(result[0].retrieval_branches) == {
            "text_dense",
            "text_sparse",
            "multimodal_dense",
        }
        assert all(item.knowledge_base_id == base and item.version_id == version for item in result)
        assert out_of_scope not in {item.point_id for item in result}
        for branch_names in ABLATION_GRID.values():
            ablated = await store.search(
                KnowledgeVectorSearch(
                    knowledge_base_ids=(base,),
                    version_ids=(version,),
                    embeddings=_bundle(),
                    branch_limit=8,
                    final_limit=2,
                    branch_names=branch_names,
                )
            )
            assert ablated[0].point_id == target
            assert ablated[0].retrieval_branches == branch_names
            assert all(
                item.knowledge_base_id == base and item.version_id == version for item in ablated
            )
    finally:
        if await client.collection_exists(collection):
            await client.delete_collection(collection)
        await client.close()
