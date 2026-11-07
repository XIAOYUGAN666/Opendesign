from __future__ import annotations

import asyncio
from uuid import UUID

import pytest

from src.modules.knowledge.ingestion.worker import KnowledgeWorker


@pytest.mark.asyncio
async def test_recovery_returns_before_deletion_effect_and_stop_owns_it():
    entered, released = asyncio.Event(), asyncio.Event()
    calls = []

    class Pipeline:
        async def run(self, identifier):
            calls.append(("operation", identifier))

    async def page(kind, cursor, limit):
        assert limit == 128
        return (UUID(int=1),) if kind == "deletion" and cursor is None else ()

    async def delete(identifier):
        calls.append(("deletion", identifier))
        entered.set()
        await released.wait()

    worker = KnowledgeWorker(
        Pipeline(),
        recovery_page_loader=page,
        deletion_runner=delete,
        concurrency=1,
        shutdown_grace_seconds=0.05,
    )
    await worker.start()
    try:
        await asyncio.wait_for(worker.recover_nonterminal(), 0.5)
        await asyncio.wait_for(entered.wait(), 0.5)
        assert calls == [("deletion", UUID(int=1))]
    finally:
        await worker.stop()
    assert not worker._tasks


@pytest.mark.asyncio
async def test_recovery_pages_use_same_worker_and_distinct_kind_dedup():
    shared = UUID(int=1)
    operations, deletions, pages = [], [], []

    class Pipeline:
        async def run(self, identifier):
            operations.append(identifier)

    async def page(kind, cursor, limit):
        pages.append((kind, cursor))
        if kind == "deletion":
            return tuple(UUID(int=i) for i in range(1, 129)) if cursor is None else (UUID(int=129),)
        return (shared,) if kind == "ingestion" else ()

    async def delete(identifier):
        deletions.append(identifier)

    worker = KnowledgeWorker(
        Pipeline(), recovery_page_loader=page, deletion_runner=delete, concurrency=2
    )
    await worker.start()
    try:
        await worker.recover_nonterminal()
        await worker.recover_nonterminal()
        await asyncio.wait_for(worker.wait_idle(), 2)
        assert operations == [shared]
        assert len(set(deletions)) == len(deletions) == 129
        assert ("deletion", UUID(int=128)) in pages
        assert pages[0] == ("deletion", None)
    finally:
        await worker.stop()


@pytest.mark.asyncio
async def test_same_operation_is_deduplicated_and_graceful_stop_closes_admission():
    entered, release = asyncio.Event(), asyncio.Event()
    calls = []

    class Pipeline:
        async def run(self, identifier):
            calls.append(identifier)
            entered.set()
            await release.wait()

    async def empty_page(kind, cursor, limit):
        return ()

    worker = KnowledgeWorker(Pipeline(), recovery_page_loader=empty_page, concurrency=1)
    await worker.start()
    await worker.enqueue(UUID(int=1))
    await entered.wait()
    await worker.enqueue(UUID(int=1))
    release.set()
    await worker.stop()
    assert calls == [UUID(int=1)]
    with pytest.raises(RuntimeError, match="not accepting"):
        await worker.enqueue(UUID(int=2))


@pytest.mark.asyncio
async def test_stop_does_not_leave_a_sentinel_for_an_already_cancelled_consumer():
    class Pipeline:
        async def run(self, identifier):
            raise asyncio.CancelledError

    async def empty_page(kind, cursor, limit):
        return ()

    worker = KnowledgeWorker(Pipeline(), recovery_page_loader=empty_page, concurrency=1)
    await worker.start()
    await worker.enqueue(UUID(int=1))
    await asyncio.gather(*worker._tasks, return_exceptions=True)
    await worker.stop()
    await asyncio.wait_for(worker.wait_idle(), 0.1)


@pytest.mark.asyncio
async def test_generation_retry_retains_dedup_for_the_new_scheduled_attempt(monkeypatch):
    first, release_first, second, release_second = (asyncio.Event() for _ in range(4))
    calls = []
    generation = UUID(int=1)
    terminal = False

    class Pipeline:
        async def run(self, identifier):
            nonlocal terminal
            calls.append(identifier)
            if len(calls) == 1:
                first.set()
                await release_first.wait()
            else:
                second.set()
                await release_second.wait()
                terminal = True

    async def empty_page(kind, cursor, limit):
        return ()

    async def current_generation(identifier):
        return None if terminal else generation

    worker = KnowledgeWorker(Pipeline(), recovery_page_loader=empty_page, concurrency=1)
    monkeypatch.setattr(worker, "_current_generation", current_generation)
    await worker.start()
    try:
        await worker.enqueue(UUID(int=1))
        await asyncio.wait_for(first.wait(), 1)
        generation = UUID(int=2)
        await worker.enqueue(UUID(int=1))
        release_first.set()
        await asyncio.wait_for(second.wait(), 1)
        await worker.enqueue(UUID(int=1))
        release_second.set()
        await asyncio.wait_for(worker.wait_idle(), 1)
        assert calls == [UUID(int=1), UUID(int=1)]
    finally:
        await worker.stop()


@pytest.mark.asyncio
async def test_enqueue_during_busy_claim_cleanup_is_not_lost_with_unchanged_generation(monkeypatch):
    busy, released, completed = asyncio.Event(), asyncio.Event(), asyncio.Event()
    terminal = False
    calls = []

    class Pipeline:
        async def run(self, identifier):
            nonlocal terminal
            calls.append(identifier)
            if len(calls) == 1:
                busy.set()
                await released.wait()  # physical claim was busy; no durable work was done
            else:
                terminal = True
                completed.set()

    async def page(kind, cursor, limit):
        return ()

    async def current_generation(identifier):
        return None if terminal else UUID(int=7)

    worker = KnowledgeWorker(Pipeline(), recovery_page_loader=page, concurrency=1)
    monkeypatch.setattr(worker, "_current_generation", current_generation)
    await worker.start()
    try:
        await worker.enqueue(UUID(int=1))
        await busy.wait()
        await worker.enqueue(UUID(int=1))
        released.set()
        await asyncio.wait_for(completed.wait(), 0.2)
        await worker.wait_idle()
        assert calls == [UUID(int=1), UUID(int=1)]
    finally:
        await worker.stop()
