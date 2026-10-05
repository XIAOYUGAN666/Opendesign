from __future__ import annotations

import os
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from qdrant_client import AsyncQdrantClient, models

from src.modules.knowledge.enums import PointKind, SourceKind
from src.modules.knowledge.integrations.qdrant import (
    KnowledgePayload,
    KnowledgePoint,
    QdrantKnowledgeStore,
    SparseVectorValues,
)

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_KNOWLEDGE_QDRANT_LIVE") != "1",
    reason="set RUN_KNOWLEDGE_QDRANT_LIVE=1 for the isolated live Qdrant test",
)


def _point(base_id: UUID, document_id: UUID, version_id: UUID) -> KnowledgePoint:
    point_id = UUID(int=9001)
    return KnowledgePoint(
        point_id=point_id,
        vectors={
            "text_dense": (1.0,) + (0.0,) * 1535,
            "text_sparse": SparseVectorValues(indices=(7,), values=(1.0,)),
        },
        payload=KnowledgePayload(
            knowledge_base_id=base_id,
            document_id=document_id,
            version_id=version_id,
            source_kind=SourceKind.LOCAL_FILE,
            point_kind=PointKind.TEXT_CHUNK,
            block_id=UUID(int=4),
            content="isolated live contract",
            source_filename="contract.pdf",
            source_mime_type="application/pdf",
            source_sha256="a" * 64,
            raw_block={"type": "text", "text": "isolated live contract"},
            raw_block_sha256="b" * 64,
            created_at=datetime(2026, 9, 12, tzinfo=UTC),
        ),
    )


@pytest.mark.asyncio
async def test_live_schema_idempotency_tenant_isolation_and_exact_cleanup() -> None:
    url = os.getenv("QDRANT_URL", "http://127.0.0.1:6333")
    collection = "knowledge_contract_" + uuid4().hex
    client = AsyncQdrantClient(url=url, timeout=30)
    store = QdrantKnowledgeStore(client, collection_name=collection)
    base_id, other_base = uuid4(), uuid4()
    document_id, version_id = uuid4(), uuid4()
    point = _point(base_id, document_id, version_id)
    try:
        await store.ensure_schema()
        await store.upsert_points(base_id, (point,))
        await store.upsert_points(base_id, (point,))
        verification = await store.verify_points(base_id, (point.point_id,))
        assert verification.version_ids == {point.point_id: version_id}
        assert verification.vector_names[point.point_id] == {
            "text_dense",
            "text_sparse",
        }

        assert await client.count(
            collection,
            count_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="knowledge_base_id", match=models.MatchValue(value=str(base_id))
                    )
                ]
            ),
            exact=True,
        ) == models.CountResult(count=1)
        assert await client.count(
            collection,
            count_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="knowledge_base_id",
                        match=models.MatchValue(value=str(other_base)),
                    )
                ]
            ),
            exact=True,
        ) == models.CountResult(count=0)

        await store.delete_document(base_id, document_id)
        assert (await client.count(collection, exact=True)).count == 0
        await store.delete_base(base_id)
    finally:
        if await client.collection_exists(collection):
            await client.delete_collection(collection)
        await client.close()
