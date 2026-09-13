from __future__ import annotations

import asyncio
from types import SimpleNamespace
from uuid import UUID

import pytest
from qdrant_client import models

from src.modules.knowledge.enums import KnowledgeErrorCategory, PointKind
from src.modules.knowledge.integrations.qdrant import (
    KnowledgePayload,
    KnowledgePoint,
    QdrantIntegrationError,
    QdrantKnowledgeStore,
)


def _info(*, dense_size: int = 1536):
    return SimpleNamespace(
        config=SimpleNamespace(
            params=SimpleNamespace(
                vectors={
                    "text_dense": models.VectorParams(
                        size=dense_size, distance=models.Distance.COSINE
                    ),
                    "multimodal_dense": models.VectorParams(
                        size=768, distance=models.Distance.COSINE
                    ),
                },
                sparse_vectors={
                    "text_sparse": models.SparseVectorParams(modifier=models.Modifier.IDF)
                },
            )
        ),
        payload_schema={
            "knowledge_base_id": SimpleNamespace(
                data_type=models.PayloadSchemaType.KEYWORD,
                params=models.KeywordIndexParams(type="keyword", is_tenant=True),
            ),
            "document_id": SimpleNamespace(data_type=models.PayloadSchemaType.UUID, params=None),
            "version_id": SimpleNamespace(data_type=models.PayloadSchemaType.UUID, params=None),
            "point_kind": SimpleNamespace(data_type=models.PayloadSchemaType.KEYWORD, params=None),
            "page_index": SimpleNamespace(data_type=models.PayloadSchemaType.INTEGER, params=None),
        },
    )


class _FakeClient:
    def __init__(self, *, exists: bool = False, info=None) -> None:
        self.exists = exists
        self.info = info or _info()
        self.calls: list[tuple[str, object]] = []
        self.records: dict[str, SimpleNamespace] = {}

    async def collection_exists(self, name: str) -> bool:
        self.calls.append(("exists", name))
        return self.exists

    async def create_collection(self, collection_name: str, **kwargs) -> bool:
        self.calls.append(("create", kwargs))
        self.exists = True
        return True

    async def create_payload_index(self, collection_name: str, field_name: str, **kwargs):
        self.calls.append(("index", field_name))
        return SimpleNamespace(status=models.UpdateStatus.COMPLETED)

    async def get_collection(self, name: str):
        self.calls.append(("get", name))
        return self.info

    async def upsert(self, collection_name: str, points, *, wait: bool):
        self.calls.append(("upsert", (len(points), wait)))
        for point in points:
            self.records[str(point.id)] = SimpleNamespace(
                id=point.id, payload=point.payload, vector=point.vector
            )
        return SimpleNamespace(status=models.UpdateStatus.COMPLETED)

    async def retrieve(self, collection_name: str, ids, **kwargs):
        self.calls.append(("retrieve", tuple(str(value) for value in ids)))
        return [self.records[str(value)] for value in ids if str(value) in self.records]

    async def delete(self, collection_name: str, selector, *, wait: bool):
        self.calls.append(("delete", (selector, wait)))
        return SimpleNamespace(status=models.UpdateStatus.COMPLETED)

    async def count(self, collection_name: str, *, count_filter, exact: bool):
        self.calls.append(("count", (count_filter, exact)))
        return SimpleNamespace(count=0)


class _MeasuredWriteClient(_FakeClient):
    def __init__(self) -> None:
        super().__init__()
        self.active_writes = 0
        self.maximum_writes = 0

    async def upsert(self, collection_name: str, points, *, wait: bool):
        self.active_writes += 1
        self.maximum_writes = max(self.maximum_writes, self.active_writes)
        await asyncio.sleep(0.01)
        try:
            return await super().upsert(collection_name, points, wait=wait)
        finally:
            self.active_writes -= 1


def _point(index: int, base_id: UUID | None = None) -> KnowledgePoint:
    base_id = base_id or UUID(int=1)
    return KnowledgePoint(
        point_id=UUID(int=1000 + index),
        vectors={"text_dense": (1.0,) + (0.0,) * 1535},
        payload=KnowledgePayload(
            knowledge_base_id=base_id,
            document_id=UUID(int=2),
            version_id=UUID(int=3),
            source_kind="local_file",
            point_kind=PointKind.TEXT_CHUNK,
            block_id=UUID(int=4),
            content="safe",
            source_filename="safe.pdf",
            source_mime_type="application/pdf",
            source_sha256="a" * 64,
            raw_block={"type": "text", "text": "safe"},
            raw_block_sha256="b" * 64,
            created_at="2026-09-12T00:00:00Z",
        ),
    )


@pytest.mark.asyncio
async def test_schema_is_exact_and_indexes_precede_first_batched_write() -> None:
    client = _FakeClient()
    store = QdrantKnowledgeStore(client, batch_size=64)
    await store.ensure_schema()
    await store.upsert_points(UUID(int=1), tuple(_point(index) for index in range(130)))

    names = [call[0] for call in client.calls]
    assert names.index("create") < names.index("index") < names.index("upsert")
    create = next(value for name, value in client.calls if name == "create")
    assert set(create["vectors_config"]) == {"text_dense", "multimodal_dense"}  # type: ignore[index]
    assert set(create["sparse_vectors_config"]) == {"text_sparse"}  # type: ignore[index]
    assert [value for name, value in client.calls if name == "upsert"] == [
        (64, True),
        (64, True),
        (2, True),
    ]


@pytest.mark.asyncio
async def test_write_concurrency_limit_is_shared_across_jobs() -> None:
    client = _MeasuredWriteClient()
    store = QdrantKnowledgeStore(client, write_concurrency=1)
    await store.ensure_schema()

    await asyncio.gather(
        store.upsert_points(UUID(int=1), (_point(0),)),
        store.upsert_points(UUID(int=1), (_point(1),)),
    )

    assert client.maximum_writes == 1


@pytest.mark.asyncio
async def test_existing_schema_mismatch_fails_without_mutation() -> None:
    client = _FakeClient(exists=True, info=_info(dense_size=12))
    store = QdrantKnowledgeStore(client)
    with pytest.raises(QdrantIntegrationError) as failure:
        await store.ensure_schema()
    assert failure.value.category == KnowledgeErrorCategory.QDRANT_SCHEMA_MISMATCH
    assert not any(name in {"create", "index", "delete"} for name, _ in client.calls)


@pytest.mark.asyncio
async def test_point_and_request_byte_ceilings_fail_before_network_write() -> None:
    client = _FakeClient()
    store = QdrantKnowledgeStore(client, max_point_bytes=128, max_request_bytes=256)
    await store.ensure_schema()
    with pytest.raises(ValueError, match="point byte budget"):
        await store.upsert_points(UUID(int=1), (_point(0),))
    assert not any(name == "upsert" for name, _ in client.calls)


@pytest.mark.asyncio
async def test_verify_and_delete_are_tenant_scoped_and_no_unfiltered_api_exists() -> None:
    client = _FakeClient()
    store = QdrantKnowledgeStore(client)
    await store.ensure_schema()
    point = _point(0)
    await store.upsert_points(UUID(int=1), (point,))
    result = await store.verify_points(UUID(int=1), (point.point_id,))
    assert result.verified_ids == (point.point_id,)
    await store.delete_document(UUID(int=1), UUID(int=2))
    await store.delete_base(UUID(int=1))
    selectors = [value[0] for name, value in client.calls if name == "delete"]
    assert all(len(selector.filter.must) >= 1 for selector in selectors)
    assert len(selectors[0].filter.must) == 2
    assert len([value for name, value in client.calls if name == "count"]) == 2
    assert not hasattr(store, "scroll") and not hasattr(store, "query")
