"""Opt-in real query encoders plus disposable Qdrant fused retrieval."""

from __future__ import annotations

import os
from uuid import uuid4

import pytest
from qdrant_client import AsyncQdrantClient, models

from src.modules.knowledge.integrations.openai_embeddings import FastEmbedBM25, OpenAITextEmbeddings
from src.modules.knowledge.integrations.openrouter_embeddings import OpenRouterMultimodalEmbeddings
from src.modules.knowledge.integrations.qdrant import KnowledgeVectorSearch, QdrantKnowledgeStore
from src.modules.knowledge.retrieval.query_embeddings import create_query_embeddings

RUN_LIVE = os.getenv("RUN_KNOWLEDGE_RETRIEVAL_EMBEDDINGS_LIVE") == "1"
HAS_CREDENTIALS = bool(os.getenv("OPENAI_API_KEY")) and bool(os.getenv("OPENROUTER_API_KEY"))
if RUN_LIVE and not HAS_CREDENTIALS:
    raise pytest.UsageError("real retrieval probe requires OPENAI_API_KEY and OPENROUTER_API_KEY")

pytestmark = [
    pytest.mark.provider_live,
    pytest.mark.qdrant_live,
    pytest.mark.skipif(
        not (RUN_LIVE and HAS_CREDENTIALS),
        reason="set RUN_KNOWLEDGE_RETRIEVAL_EMBEDDINGS_LIVE=1 and both provider credentials",
    ),
]


@pytest.mark.asyncio
async def test_real_query_vectors_match_three_named_qdrant_spaces() -> None:
    query = "synthetic bridge span"
    bundle = await create_query_embeddings(
        OpenAITextEmbeddings(os.environ["OPENAI_API_KEY"]),
        FastEmbedBM25(),
        OpenRouterMultimodalEmbeddings(os.environ["OPENROUTER_API_KEY"]),
        query,
        timeout_seconds=90,
    )
    assert bundle.text_dense.dimensions == 1536
    assert bundle.multimodal_dense.dimensions == 768
    assert bundle.text_sparse.indices

    url = os.getenv("QDRANT_URL", "http://127.0.0.1:6333")
    collection = "knowledge_retrieval_real_" + uuid4().hex
    client = AsyncQdrantClient(url=url, timeout=45)
    store = QdrantKnowledgeStore(client, collection_name=collection)
    base, version, doc, target, distractor = (uuid4() for _ in range(5))
    payload = {
        "knowledge_base_id": str(base),
        "document_id": str(doc),
        "version_id": str(version),
        "point_kind": "text_chunk",
        "page_index": 0,
        "content": "synthetic bridge span",
    }
    try:
        await store.ensure_schema()
        await client.upsert(
            collection,
            points=[
                models.PointStruct(
                    id=target,
                    vector={
                        "text_dense": list(bundle.text_dense.values),
                        "text_sparse": models.SparseVector(
                            indices=list(bundle.text_sparse.indices),
                            values=list(bundle.text_sparse.values),
                        ),
                        "multimodal_dense": list(bundle.multimodal_dense.values),
                    },
                    payload=payload,
                ),
                models.PointStruct(
                    id=distractor,
                    vector={"text_dense": [1.0] + [0.0] * 1535},
                    payload=payload,
                ),
            ],
            wait=True,
        )
        await store.verify_search_schema()
        result = await store.search(
            KnowledgeVectorSearch(
                knowledge_base_ids=(base,),
                version_ids=(version,),
                embeddings=bundle,
                branch_limit=8,
                final_limit=2,
            )
        )
        assert result[0].point_id == target
        assert set(result[0].retrieval_branches) == {
            "text_dense",
            "text_sparse",
            "multimodal_dense",
        }
    finally:
        if await client.collection_exists(collection):
            await client.delete_collection(collection)
        await client.close()
