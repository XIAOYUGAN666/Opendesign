"""Explicit disposable Qdrant operations checks, separate from product API."""

from __future__ import annotations

import os
from uuid import uuid4

import pytest
from qdrant_client import AsyncQdrantClient, models

from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.integrations.qdrant import (
    QdrantIntegrationError,
    QdrantKnowledgeStore,
)
from tests.compatibility.knowledge.retrieval_probe import probe_qdrant_status

pytestmark = [
    pytest.mark.qdrant_live,
    pytest.mark.skipif(
        os.getenv("RUN_KNOWLEDGE_RETRIEVAL_QDRANT_LIVE") != "1",
        reason="set RUN_KNOWLEDGE_RETRIEVAL_QDRANT_LIVE=1 for isolated Qdrant operations checks",
    ),
]


@pytest.mark.asyncio
async def test_operator_endpoints_report_shape_without_proxying_bodies() -> None:
    probe = await probe_qdrant_status(os.getenv("QDRANT_URL", "http://127.0.0.1:6333"))
    assert probe.healthz == probe.livez == probe.readyz == probe.metrics == 200
    assert probe.metrics_shape_ok
    assert set(probe.__dataclass_fields__) == {
        "healthz",
        "livez",
        "readyz",
        "metrics",
        "metrics_shape_ok",
    }


@pytest.mark.asyncio
async def test_strict_mode_rejects_unindexed_filter_and_schema_mismatch_fails_closed() -> None:
    collection = "knowledge_retrieval_ops_" + uuid4().hex
    client = AsyncQdrantClient(url=os.getenv("QDRANT_URL", "http://127.0.0.1:6333"), timeout=10)
    store = QdrantKnowledgeStore(client, collection_name=collection)
    try:
        await store.ensure_schema()
        await client.update_collection(
            collection_name=collection,
            strict_mode_config=models.StrictModeConfig(
                enabled=True, unindexed_filtering_retrieve=False
            ),
        )
        with pytest.raises(Exception) as unsafe:
            await client.query_points(
                collection_name=collection,
                query=[1.0] + [0.0] * 1535,
                using="text_dense",
                query_filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="unsafe_unindexed", match=models.MatchValue(value="synthetic")
                        )
                    ]
                ),
            )
        assert getattr(unsafe.value, "status_code", None) == 400
        # An incompatible vector dimension is not repaired by a retrieval read.
        # Use a separate deliberately mismatched collection below instead of
        # mutating the production-compatible test collection in place.
    finally:
        if await client.collection_exists(collection):
            await client.delete_collection(collection)
        await client.close()

    mismatch = "knowledge_retrieval_mismatch_" + uuid4().hex
    other = AsyncQdrantClient(url=os.getenv("QDRANT_URL", "http://127.0.0.1:6333"), timeout=10)
    try:
        await other.create_collection(
            collection_name=mismatch,
            vectors_config={
                "text_dense": models.VectorParams(size=4, distance=models.Distance.COSINE)
            },
        )
        mismatched_store = QdrantKnowledgeStore(other, collection_name=mismatch)
        with pytest.raises(QdrantIntegrationError) as failure:
            await mismatched_store.verify_search_schema()
        assert failure.value.category == KnowledgeErrorCategory.QDRANT_SCHEMA_MISMATCH
    finally:
        if await other.collection_exists(mismatch):
            await other.delete_collection(mismatch)
        await other.close()
