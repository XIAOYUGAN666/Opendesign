"""Synthetic PostgreSQL and isolated Qdrant deletion performance gate."""

from __future__ import annotations

import asyncio
import os
from time import perf_counter
from uuid import uuid4

import pytest
from qdrant_client import AsyncQdrantClient

from src.modules.knowledge.deletion import KnowledgeDeletionCoordinator
from src.modules.knowledge.integrations.qdrant import (
    QdrantKnowledgeStore,
    knowledge_scope,
)
from src.modules.knowledge.publication import PublicationService
from src.modules.knowledge.research import ResearchService
from src.modules.knowledge.retrieval.contracts import SelectedScope
from tests.integration.knowledge import test_generation_coordinator as generation_tests
from tests.integration.knowledge.test_generation_coordinator import (
    candidate,
    fixture,
    publish,
    ready,
    run,
)
from tests.integration.knowledge.test_research_context import AGENT, CORRELATION

database = generation_tests.database

pytestmark = [
    pytest.mark.compatibility,
    pytest.mark.qdrant_live,
    pytest.mark.skipif(
        not os.getenv("KNOWLEDGE_DELETION_TEST_QDRANT_URL"),
        reason="an isolated Qdrant endpoint is required",
    ),
]


class ObservedClient:
    def __init__(self, client):
        self.client = client
        self.writes = []
        self.counts = []

    def __getattr__(self, name):
        return getattr(self.client, name)

    async def create_collection(self, *args, **kwargs):
        self.writes.append("create_collection")
        return await self.client.create_collection(*args, **kwargs)

    async def upsert(self, *args, **kwargs):
        self.writes.append("upsert")
        return await self.client.upsert(*args, **kwargs)

    async def count(self, collection_name, *, count_filter, exact):
        self.counts.append((count_filter, exact))
        return await self.client.count(collection_name, count_filter=count_filter, exact=exact)


@pytest.mark.parametrize("survivors", [1, 8])
def test_live_delete_cost_and_recall(database, tmp_path, survivors):
    async def exercise():
        client = AsyncQdrantClient(url=os.environ["KNOWLEDGE_DELETION_TEST_QDRANT_URL"], timeout=20)
        observed = ObservedClient(client)
        collection = f"test_document_revisions_{uuid4().hex}"
        vectors = QdrantKnowledgeStore(observed, collection_name=collection)
        engine, sessions, store, provider, _, coordinator = await fixture(
            database,
            tmp_path,
            vector_store=vectors,
        )
        base = uuid4()
        try:
            manifests = []
            canonicals = []
            for index in range(survivors + 1):
                job, canonical = await candidate(
                    sessions,
                    store,
                    base=base,
                    text=f"timber connection {index}",
                )
                observed.writes.clear()
                calls_before = provider.calls
                started = perf_counter()
                manifest = await ready(coordinator, job, canonical)
                await publish(sessions, store, job, manifest)
                if index == survivors:
                    assert observed.writes == ["upsert"] and provider.calls == calls_before + 1
                    print(
                        f"MEASURE incremental upload survivors={survivors} "
                        f"published_ms={(perf_counter() - started) * 1000:.1f} "
                        "new_collections=0 upserts=1 embedding_calls=1"
                    )
                manifests.append(manifest)
                canonicals.append(canonical)
            # The last document has one historical placement at either scale.
            target = canonicals[-1]
            survivors_ids = tuple(canonical.id for canonical in canonicals[:-1])
            current = manifests[-1]
            before = {item.name for item in (await client.get_collections()).collections}
            calls = provider.calls
            observed.writes.clear()
            research = ResearchService(sessions, store)
            scope = SelectedScope(kind="selected", knowledge_base_ids=(base,))
            deletion = KnowledgeDeletionCoordinator(
                sessions,
                store,
                vectors,
                coordinator,
                PublicationService(sessions, store),
                profile=current.profile,
            )
            started = perf_counter()
            receipt_id = await deletion._admit(base, target.document_id, None)
            context = await research.open(scope, CORRELATION, principal=AGENT)
            assert {member.canonical_revision_id for member in context.members} == set(
                survivors_ids
            )
            hidden_ms = (perf_counter() - started) * 1000
            assert context.generation_id == current.generation_id
            for branch, query in (
                ("lexical", "timber"),
                ("text_dense", (0.1,) * 2048),
            ):
                hits = await vectors.recall(
                    generation_id=current.generation_id,
                    profile_sha256=current.profile.sha256,
                    base_id=base,
                    canonical_ids=survivors_ids,
                    branch=branch,
                    query=query,
                    limit=30,
                )
                assert hits and {hit.canonical_id for hit in hits} <= set(survivors_ids)
            target_scope = knowledge_scope(
                base,
                document_id=target.document_id,
                effective=None,
            )
            assert (await client.count(collection, count_filter=target_scope, exact=True)).count > 0
            cleanup_start = perf_counter()
            result = await deletion.resume(receipt_id)
            finished_ms = hidden_ms + (perf_counter() - cleanup_start) * 1000
            assert result.state == "deleted"
            assert (
                await client.count(collection, count_filter=target_scope, exact=True)
            ).count == 0
            after = {item.name for item in (await client.get_collections()).collections}
            assert before == after and not observed.writes and provider.calls == calls
            assert observed.counts == [(target_scope, True)]
            readback = await research.open(scope, CORRELATION, principal=AGENT)
            assert readback.generation_id == current.generation_id
            assert readback.members == context.members
            print(
                f"MEASURE incremental deletion survivors={survivors} "
                f"hidden_ms={hidden_ms:.1f} completed_ms={finished_ms:.1f} "
                f"new_collections={len(after - before)} upserts={observed.writes.count('upsert')} "
                f"embedding_calls={provider.calls - calls}"
            )
        finally:
            await engine.dispose()
            if await client.collection_exists(collection):
                await client.delete_collection(collection)
            await client.close()

    run(exercise())


def test_live_batch_remove_all_reuses_single_document_cleanup(database, tmp_path):
    from dataclasses import replace

    from src.modules.knowledge.schemas import KnowledgeDocumentBatchCommand, KnowledgeDocumentTarget
    from src.modules.knowledge.service import KnowledgeService

    async def exercise():
        client = AsyncQdrantClient(url=os.environ["KNOWLEDGE_DELETION_TEST_QDRANT_URL"], timeout=20)
        observed = ObservedClient(client)
        collection = f"test_document_revisions_{uuid4().hex}"
        vectors = QdrantKnowledgeStore(observed, collection_name=collection)
        engine, sessions, store, provider, _, coordinator = await fixture(
            database,
            tmp_path,
            vector_store=vectors,
        )
        base = uuid4()
        pending = []

        class Queue:
            async def enqueue_deletion(self, job_id):
                pending.append(job_id)

        try:
            documents = []
            for index in range(3):
                job, canonical = await candidate(
                    sessions, store, base=base, text=f"synthetic {index}"
                )
                manifest = await ready(coordinator, job, canonical)
                await publish(sessions, store, job, manifest)
                documents.append(canonical.document_id)
            deletion = KnowledgeDeletionCoordinator(
                sessions,
                store,
                vectors,
                coordinator,
                PublicationService(sessions, store),
                profile=manifest.profile,
            )
            service = replace(
                KnowledgeService(sessions, store), worker=Queue(), deletion_coordinator=deletion
            )
            observed.writes.clear()
            calls = provider.calls
            batch = await service.submit_document_batch(
                base,
                KnowledgeDocumentBatchCommand(
                    action="delete",
                    targets=tuple(
                        KnowledgeDocumentTarget(document_id=id, expected_revision=1)
                        for id in documents
                    ),
                ),
                uuid4(),
            )
            assert batch.state == "applied" and len(pending) == 3
            assert (await service.get_base(base)).documents == ()
            research = ResearchService(sessions, store)
            scope = SelectedScope(kind="selected", knowledge_base_ids=(base,))
            assert not (await research.open(scope, CORRELATION, principal=AGENT)).members
            # Durable receipts can be resumed by a fresh coordinator after admission.
            resumed = KnowledgeDeletionCoordinator(
                sessions,
                store,
                QdrantKnowledgeStore(observed, collection_name=collection),
                coordinator,
                PublicationService(sessions, store),
                profile=manifest.profile,
            )
            assert all(
                result.state == "deleted"
                for result in await asyncio.gather(*(resumed.resume(id) for id in pending))
            )
            assert not observed.writes and provider.calls == calls
            assert len(observed.counts) == 3
            assert all(exact for _, exact in observed.counts)
            for id in documents:
                scope_filter = knowledge_scope(base, document_id=id, effective=None)
                assert (
                    await client.count(
                        collection,
                        count_filter=scope_filter,
                        exact=True,
                    )
                ).count == 0
            assert (await service.get_base(base)).state == "active"
        finally:
            await engine.dispose()
            if await client.collection_exists(collection):
                await client.delete_collection(collection)
            await client.close()

    run(exercise())
