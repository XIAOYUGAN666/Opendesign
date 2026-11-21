import asyncio
from uuid import uuid4

import pytest
from qdrant_client import models
from qdrant_client.http.exceptions import UnexpectedResponse

from src.modules.knowledge.indexing.profile import KnowledgeIndexProfile
from src.modules.knowledge.indexing.qdrant import KnowledgeQdrantIndex


class Storage:
    def __init__(self):
        self.requests = []
        self.failing = asyncio.Event()

    async def upsert(self, collection, *, points, wait, ordering):
        self.requests.append(tuple(point.id for point in points))
        assert wait and ordering == models.WriteOrdering.STRONG
        if len(self.requests) < 3:
            self.failing.set()
            raise UnexpectedResponse(503, "Service Unavailable", b"", {})
        return models.UpdateResult(operation_id=1, status=models.UpdateStatus.COMPLETED)


async def test_retry_reuses_identical_points_and_backoff_can_cancel(monkeypatch):
    client = Storage()
    index = KnowledgeQdrantIndex(client)

    async def ensure(profile):
        return None

    monkeypatch.setattr(index, "ensure", ensure)
    profile = KnowledgeIndexProfile()
    point_id = uuid4()
    points = (models.PointStruct(id=str(point_id), vector={}, payload={"kind": "metadata"}),)
    assert await index.put(profile, points) == (point_id,)
    assert client.requests == [(str(point_id),)] * 3

    client.requests.clear()
    client.failing.clear()
    work = asyncio.create_task(index.put(profile, points))
    await client.failing.wait()
    work.cancel()
    with pytest.raises(asyncio.CancelledError):
        await work
    assert client.requests == [(str(point_id),)]
