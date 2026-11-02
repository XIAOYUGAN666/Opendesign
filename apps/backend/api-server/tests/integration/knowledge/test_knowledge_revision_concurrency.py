from __future__ import annotations

import asyncio
from dataclasses import replace
from uuid import uuid4

from tests.integration.knowledge.test_default_ingestion_pipeline import _integrations
from tests.integration.knowledge.test_knowledge_catalog_api import HEADERS
from tests.integration.knowledge.test_knowledge_management_api import (
    published_client,
    wait_operation,
)


def test_deletion_barrier_does_not_starve_owner_database_writes(postgres_url, tmp_path):
    from alembic import command
    from sqlalchemy import event, func, select
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from src.modules.knowledge.artifacts.store import ArtifactStore
    from src.modules.knowledge.deletion import KnowledgeDeletionCoordinator
    from src.modules.knowledge.models import KnowledgeDeletionJob
    from tests.integration.knowledge.test_knowledge_catalog_api import _config

    command.upgrade(_config(postgres_url), "head")

    async def exercise():
        engine = create_async_engine(postgres_url, pool_size=2, max_overflow=0, pool_timeout=1)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        coordinator = KnowledgeDeletionCoordinator(
            factory,
            ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024),
            _integrations().vector_store,
        )
        claim_id = uuid4()
        key = int.from_bytes(claim_id.bytes[:8], "big", signed=True)
        started = asyncio.Event()

        @event.listens_for(engine.sync_engine, "before_cursor_execute")
        def observe(_connection, _cursor, statement, _parameters, _context, _many):
            if "pg_advisory_lock" in statement or "pg_try_advisory_lock" in statement:
                started.set()

        try:
            async with factory() as owner:
                await owner.scalar(select(func.pg_advisory_lock(key)))
                started.clear()
                job = KnowledgeDeletionJob(
                    knowledge_base_id=uuid4(), checkpoint_json={"ingestionJobIds": [str(claim_id)]}
                )
                barrier = asyncio.create_task(coordinator._await_ingestion_quiescence(job))
                try:
                    await asyncio.wait_for(started.wait(), 3)
                    # The owner must still be able to record its terminal state while
                    # deletion waits. Only one spare physical connection is available.
                    async with factory() as bookkeeping:
                        assert await bookkeeping.scalar(select(1)) == 1
                finally:
                    await owner.scalar(select(func.pg_advisory_unlock(key)))
                    await asyncio.wait_for(barrier, 5)
        finally:
            await engine.dispose()

    asyncio.run(exercise(), loop_factory=asyncio.SelectorEventLoop)


class BlockingText:
    def __init__(self, inner):
        self.inner = inner
        self.entered = set()
        self.release = asyncio.Event()
        self.changed_calls = 0

    async def embed_documents(self, inputs):
        for item in inputs:
            if item.content in {"edit A", "edit B"}:
                self.changed_calls += 1
                self.entered.add(item.content)
                if len(self.entered) == 2:
                    self.release.set()
                await asyncio.wait_for(self.release.wait(), timeout=5)
        return await self.inner.embed_documents(inputs)


def test_rebase_keeps_other_committed_targets(postgres_url, tmp_path):
    bundle = _integrations()
    text = BlockingText(bundle.text_embeddings)
    bundle = replace(bundle, text_embeddings=text)
    with published_client(postgres_url, tmp_path, bundle) as (client, base, document, _):
        path = f"/api/v1/knowledge-bases/{base}/documents/{document}"
        ids = [str(uuid4()), str(uuid4())]
        for chunk_id in ids:
            response = client.post(
                path + "/chunk-mutations",
                headers={**HEADERS, "Idempotency-Key": str(uuid4())},
                json={
                    "action": "create",
                    "create": {
                        "chunkId": chunk_id,
                        "content": {"kind": "text_chunk", "text": "original"},
                    },
                },
            )
            assert response.status_code == 202
            assert wait_operation(client, response.json()["operationId"])["state"] == "applied"
        operations = []
        for chunk_id, value in zip(ids, ("edit A", "edit B"), strict=True):
            response = client.post(
                path + "/chunk-mutations",
                headers={**HEADERS, "Idempotency-Key": str(uuid4())},
                json={
                    "action": "patch",
                    "patch": {
                        "chunkId": chunk_id,
                        "expectedRevision": 1,
                        "fields": {"text": value},
                    },
                },
            )
            assert response.status_code == 202
            operations.append(response.json()["operationId"])
        assert [wait_operation(client, operation)["state"] for operation in operations] == [
            "applied",
            "applied",
        ]
        rows = {
            item["chunkId"]: item
            for item in client.get(path + "/chunks", headers=HEADERS).json()["items"]
        }
        assert [rows[chunk_id]["content"]["text"] for chunk_id in ids] == ["edit A", "edit B"]
        assert text.changed_calls == 2
        stale = client.post(
            path + "/chunk-mutations",
            headers={**HEADERS, "Idempotency-Key": str(uuid4())},
            json={
                "action": "patch",
                "patch": {"chunkId": ids[0], "expectedRevision": 1, "fields": {"text": "stale"}},
            },
        )
        assert stale.status_code == 409


def test_ingestion_claim_unlocks_its_physical_connection_under_pool_pressure(
    postgres_url, tmp_path, monkeypatch
):
    from sqlalchemy import create_engine, text

    from src.infrastructure import app_factory

    holder = {}
    original = app_factory.create_session_factory

    def record(settings):
        factory = original(settings)
        holder["factory"] = factory
        return factory

    monkeypatch.setattr(app_factory, "create_session_factory", record)
    bundle = _integrations()

    class HoldingText:
        async def embed_documents(self, inputs):
            # Occupy a pooled connection until publication has fully released its
            # claim. With a premature commit this captures the claim's connection.
            holder["connection"] = await holder["factory"].kw["bind"].connect()
            return await bundle.text_embeddings.embed_documents(inputs)

    with published_client(
        postgres_url, tmp_path, replace(bundle, text_embeddings=HoldingText())
    ) as (client, _base, document, _):
        try:
            client.portal.call(client.app.state.knowledge_worker.wait_idle)
            engine = create_engine(postgres_url)
            try:
                with engine.connect() as connection:
                    job = connection.execute(
                        text(
                            "SELECT id FROM knowledge_ingestion_jobs WHERE document_id=:document AND stage='published'"
                        ),
                        {"document": document},
                    ).scalar_one()
                    key = int.from_bytes(job.bytes[:8], "big", signed=True)
                    assert (
                        connection.execute(
                            text("SELECT pg_try_advisory_lock(:key)"), {"key": key}
                        ).scalar_one()
                        is True
                    )
                    assert (
                        connection.execute(
                            text("SELECT pg_advisory_unlock(:key)"), {"key": key}
                        ).scalar_one()
                        is True
                    )
            finally:
                engine.dispose()
        finally:
            if "connection" in holder:
                client.portal.call(holder["connection"].close)


def test_all_disabled_and_delete_last_publish_zero_effective_points(postgres_url, tmp_path):
    with published_client(postgres_url, tmp_path) as (client, base, document, _):
        path = f"/api/v1/knowledge-bases/{base}/documents/{document}"
        for action in ("disable", "enable", "delete"):
            before = client.get(path + "/chunks", headers=HEADERS).json()
            response = client.post(
                path + "/chunk-mutations",
                headers={**HEADERS, "Idempotency-Key": str(uuid4())},
                json={
                    "action": action,
                    "targets": [
                        {"chunkId": item["chunkId"], "expectedRevision": item["revision"]}
                        for item in before["items"]
                    ],
                },
            )
            assert response.status_code == 202
            assert wait_operation(client, response.json()["operationId"])["state"] == "applied"
            after = client.get(path + "/chunks", headers=HEADERS).json()
            assert after["versionId"] != before["versionId"]
            if action == "delete":
                assert after["total"] == 0 and after["items"] == []
            else:
                assert after["total"] == before["total"]
                assert all(item["enabled"] == (action == "enable") for item in after["items"])


def test_document_delete_seals_publication_before_waiting_for_revision(postgres_url, tmp_path):
    import threading
    import time
    from concurrent.futures import ThreadPoolExecutor

    from sqlalchemy import create_engine, text

    entered, release = threading.Event(), threading.Event()
    bundle = _integrations()

    class DeletingVectors(type(bundle.vector_store)):
        async def delete_document(self, base_id, document_id):
            self.points = tuple(
                point
                for point in self.points
                if not (
                    point.payload.knowledge_base_id == base_id
                    and point.payload.document_id == document_id
                )
            )

    bundle = replace(bundle, vector_store=DeletingVectors())

    class Blocking:
        async def embed_documents(self, inputs):
            if any(item.content == "blocked candidate" for item in inputs):
                entered.set()
                assert await asyncio.to_thread(release.wait, 10)
            return await bundle.text_embeddings.embed_documents(inputs)

    with published_client(postgres_url, tmp_path, replace(bundle, text_embeddings=Blocking())) as (
        client,
        base,
        document,
        _,
    ):
        path = f"/api/v1/knowledge-bases/{base}/documents/{document}"
        response = client.post(
            path + "/chunk-mutations",
            headers={**HEADERS, "Idempotency-Key": str(uuid4())},
            json={
                "action": "create",
                "create": {
                    "chunkId": str(uuid4()),
                    "content": {"kind": "text_chunk", "text": "blocked candidate"},
                },
            },
        )
        assert response.status_code == 202 and entered.wait(5)
        engine = create_engine(postgres_url)
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                deletion = pool.submit(client.delete, path, headers=HEADERS)
                deadline = time.monotonic() + 5
                state = None
                while time.monotonic() < deadline:
                    with engine.connect() as connection:
                        state = connection.execute(
                            text("SELECT state FROM knowledge_documents WHERE id=:id"),
                            {"id": document},
                        ).scalar_one()
                    if state in {"deleting", "deleted"}:
                        break
                    time.sleep(0.01)
                assert state in {"deleting", "deleted"}
                release.set()
                deleted = deletion.result(timeout=10)
                assert deleted.status_code == 200 and deleted.json()["state"] == "deleted"
            result = wait_operation(client, response.json()["operationId"])
            assert result["state"] in {"conflict", "failed"}
            assert client.get(path, headers=HEADERS).status_code == 404
            assert bundle.vector_store.points == ()
        finally:
            release.set()
            engine.dispose()
