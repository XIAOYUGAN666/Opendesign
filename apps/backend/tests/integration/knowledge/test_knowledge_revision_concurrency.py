from __future__ import annotations

import asyncio
from dataclasses import replace
from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.modules.knowledge.crud import current_canonical, operation_claim
from src.modules.knowledge.ingestion.checkpoints import (
    load_operation_checkpoint,
    write_operation_checkpoint,
)
from src.modules.knowledge.models import (
    IndexGeneration,
    KnowledgeDeletionJob,
    KnowledgeDocument,
    KnowledgeGenerationCatalog,
    KnowledgeIngestionJob,
    KnowledgeMutation,
)
from src.modules.knowledge.schemas import KnowledgeDocumentPatch
from tests.integration.knowledge.test_actual_revisions import (
    Queue,
    edit,
    ingested,
    publisher,
    submit,
)
from tests.integration.knowledge.test_canonical_catalog import config, run
from tests.integration.knowledge.test_knowledge_deletion import Crash, deletion_setup


def test_deletion_barrier_does_not_starve_owner_database_writes(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts, deletion, _ = await deletion_setup(postgres_url, tmp_path)
        engine, factory = parts[:2]
        small = None
        try:
            job, _, _ = await ingested(parts, tmp_path)
            journal_id = await deletion._admit(job.knowledge_base_id, job.document_id, None)
            # Two connections hold the owner and deletion execution claims.
            # The remaining connection must be released between drain retries.
            small = create_async_engine(postgres_url, pool_size=3, max_overflow=0, pool_timeout=1)
            factory = async_sessionmaker(small, expire_on_commit=False)
            deletion.session_factory = factory
            waiting = asyncio.Event()

            @event.listens_for(small.sync_engine, "before_cursor_execute")
            def observe(_connection, _cursor, statement, _parameters, _context, _many):
                if "pg_try_advisory_lock" in statement:
                    waiting.set()

            async with operation_claim(factory, job.id) as acquired:
                assert acquired
                waiting.clear()
                task = asyncio.create_task(deletion.resume(journal_id))
                await asyncio.wait_for(waiting.wait(), 3)
                async with factory.begin() as session:
                    row = await session.get(KnowledgeIngestionJob, job.id, with_for_update=True)
                    row.progress = 100  # actual owner bookkeeping has a spare connection
                    assert (
                        await session.get(KnowledgeDeletionJob, journal_id)
                    ).artifacts_deleted is False
            assert (await asyncio.wait_for(task, 10)).state == "deleted"
        finally:
            if small is not None:
                await small.dispose()
            await engine.dispose()

    run(exercise())


def test_bounded_claim_wait_keeps_gate_and_resumes_same_journal(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts, deletion, vectors = await deletion_setup(
            postgres_url, tmp_path, claim_wait_seconds=0.15
        )
        engine, factory = parts[:2]
        try:
            job, _, _ = await ingested(parts, tmp_path)
            journal_id = await deletion._admit(job.knowledge_base_id, job.document_id, None)
            async with operation_claim(factory, job.id) as acquired:
                assert acquired
                failed = await deletion.resume(journal_id)
            assert failed.state == "delete_failed" and not vectors.deletions
            async with factory() as session:
                row = await session.get(KnowledgeDeletionJob, journal_id)
                assert row.writes_blocked and not row.qdrant_deleted and not row.artifacts_deleted
                assert (
                    await session.get(KnowledgeDocument, job.document_id)
                ).state == "delete_failed"
            assert (await deletion.resume(journal_id)).state == "deleted"
            async with factory() as session:
                assert (await session.get(KnowledgeGenerationCatalog, 1)).high_water_mark == 1
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize(
    ("terminal_history", "corrupt_owned"),
    [
        pytest.param(False, False, id="current"),
        pytest.param(True, False, id="terminal_history"),
        pytest.param(False, True, id="corrupt_record"),
    ],
)
def test_document_delete_leaves_independently_staged_projection_intact(
    postgres_url, tmp_path, monkeypatch, terminal_history, corrupt_owned
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts, deletion, vectors = await deletion_setup(postgres_url, tmp_path)
        engine, factory, store = parts[:3]
        release = asyncio.Event()
        b_task = None
        try:
            a, ca, _ = await ingested(parts, tmp_path)
            b, _, mb = await ingested(parts, tmp_path, 1)
            b_operation = await submit(parts, b, edit(mb.blocks[0].block_id, "independent B edit"))
            indexed = asyncio.Event()
            coordinator = parts[9].coordinator
            original_ready = coordinator.mark_ready

            async def pause_after_upsert(*, operation_id, **kwargs):
                if operation_id == b_operation:
                    indexed.set()
                    await release.wait()
                    raise Crash()
                return await original_ready(operation_id=operation_id, **kwargs)

            monkeypatch.setattr(coordinator, "mark_ready", pause_after_upsert)
            b_task = asyncio.create_task(publisher(parts).run_revision(b_operation))
            await asyncio.wait_for(indexed.wait(), 10)
            async with factory.begin() as session:
                loaded = await load_operation_checkpoint(session, b_operation)
                reservation = loaded.checkpoint.generation_reservation
                generation = reservation.generation_id
                assert await session.get(IndexGeneration, generation) is None
                assert ca.id in reservation.inherited_canonical_ids
                (b_progress,) = reservation.partitions
                assert b_progress.canonical_revision_id == reservation.candidate_canonical_id
                if terminal_history:
                    write_operation_checkpoint(
                        loaded.operation,
                        loaded.checkpoint.model_copy(
                            update={
                                "generation_reservation": None,
                                "generation_history": (
                                    *loaded.checkpoint.generation_history,
                                    reservation,
                                ),
                            }
                        ),
                    )
                    loaded.operation.state = "failed"
                a_loaded = await load_operation_checkpoint(session, a.id)
                a_cache_record = a_loaded.checkpoint.generation_reservation.partitions[0].attempts[
                    -1
                ]

            batches = store.root / "staging" / str(b_operation) / "embedding-batches"
            b_cache = batches / f"{b_progress.attempts[-1].batch_name}.json"
            b_cache_before = b_cache.read_bytes()
            a_cache = (
                store.root
                / "staging"
                / str(a.id)
                / "embedding-batches"
                / f"{a_cache_record.batch_name}.json"
            )
            if corrupt_owned:
                a_cache.write_bytes(b"corrupt retired A cache")
                vectors.fail_delete = True

            result = await asyncio.wait_for(
                deletion.request_document_delete(a.knowledge_base_id, a.document_id), 10
            )
            if corrupt_owned:
                assert result.state == "delete_failed"
                result = await deletion.resume(result.id)
            assert result.state == "deleted"
            assert not b_task.done() and not a_cache.exists()
            assert b_cache.read_bytes() == b_cache_before
            assert all(
                scope[0] == b.knowledge_base_id for scope in vectors.scopes[generation].values()
            )
            async with factory() as session:
                assert await current_canonical(session, a.document_id) is None
                journal = await session.get(KnowledgeDeletionJob, result.id)
                assert str(generation) not in journal.checkpoint_json["generationIds"]

            release.set()
            with pytest.raises(Crash):
                await b_task
            monkeypatch.setattr(coordinator, "mark_ready", original_ready)
            if not terminal_history:
                await publisher(parts).run_revision(b_operation)
            async with factory() as session:
                mutation = await session.get(KnowledgeMutation, b_operation)
                assert mutation.state == ("failed" if terminal_history else "applied")
                assert await current_canonical(session, a.document_id) is None
                if not terminal_history:
                    assert (
                        await current_canonical(session, b.document_id)
                    ).id != b.candidate_canonical_id
        finally:
            release.set()
            if b_task is not None:
                await asyncio.gather(b_task, return_exceptions=True)
            await engine.dispose()

    run(exercise())


def test_document_delete_seals_publication_before_waiting_for_target_revision(
    postgres_url, tmp_path, monkeypatch
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts, deletion, vectors = await deletion_setup(postgres_url, tmp_path)
        engine, factory, store = parts[:3]
        release = asyncio.Event()
        try:
            a, _, manifest = await ingested(parts, tmp_path)
            operation = await submit(parts, a, edit(manifest.blocks[0].block_id, "canceled edit"))
            indexed, pruned = asyncio.Event(), asyncio.Event()
            original_ready = parts[9].coordinator.mark_ready

            async def pause(*, operation_id, **kwargs):
                if operation_id == operation:
                    indexed.set()
                    await release.wait()
                return await original_ready(operation_id=operation_id, **kwargs)

            monkeypatch.setattr(parts[9].coordinator, "mark_ready", pause)
            edit_task = asyncio.create_task(publisher(parts).run_revision(operation))
            await asyncio.wait_for(indexed.wait(), 10)
            original_enumerate = deletion._enumerate

            async def observed(job_id):
                result = await original_enumerate(job_id)
                pruned.set()
                return result

            monkeypatch.setattr(deletion, "_enumerate", observed)
            delete_task = asyncio.create_task(
                deletion.request_document_delete(a.knowledge_base_id, a.document_id)
            )
            await asyncio.wait_for(pruned.wait(), 10)
            async with factory() as session:
                assert (await session.get(KnowledgeMutation, operation)).state == "failed"
                assert (await session.get(KnowledgeDocument, a.document_id)).state == "deleting"
                assert await current_canonical(session, a.document_id) is None
            assert not vectors.deletions
            release.set()
            await edit_task
            assert (await asyncio.wait_for(delete_task, 10)).state == "deleted"
            assert not (store.root / "staging" / str(operation)).exists()
        finally:
            release.set()
            await engine.dispose()

    run(exercise())


def test_all_disabled_and_delete_last_publish_zero_effective_points(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts, deletion, vectors = await deletion_setup(postgres_url, tmp_path)
        engine, factory = parts[:2]
        try:
            a, _, _ = await ingested(parts, tmp_path)
            service = replace(parts[8], worker=Queue())
            await service.patch_document(
                a.knowledge_base_id,
                a.document_id,
                KnowledgeDocumentPatch(expected_revision=1, enabled=False),
                uuid4(),
            )
            await publisher(parts).run_metadata(service.worker.ids[-1])
            async with factory() as session:
                current = (await session.get(KnowledgeGenerationCatalog, 1)).current_generation_id
                assert current not in vectors.points
                assert vectors.upserts == 1
                assert await current_canonical(session, a.document_id) is not None
            assert (
                await deletion.request_document_delete(a.knowledge_base_id, a.document_id)
            ).state == "deleted"
            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.high_water_mark == 2 and not any(vectors.points.values())
                assert await current_canonical(session, a.document_id) is None
        finally:
            await engine.dispose()

    run(exercise())


def test_chunk_disable_enable_delete_last_keeps_original_lifecycle_assertions(
    postgres_url, tmp_path
):
    from src.modules.knowledge.schemas import KnowledgeChunkMutationCommand, KnowledgeChunkQuery

    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts, _deletion, _vectors = await deletion_setup(postgres_url, tmp_path)
        engine, factory = parts[:2]
        try:
            job, _, _ = await ingested(parts, tmp_path)
            service = replace(parts[8], worker=Queue())
            versions = set()
            for action in ("disable", "enable", "delete"):
                before = await service.list_chunks(
                    job.knowledge_base_id, job.document_id, KnowledgeChunkQuery()
                )
                assert before.items and before.total == len(before.items)
                versions.add(before.version_id)
                view = await service.submit_chunk_mutation(
                    job.knowledge_base_id,
                    job.document_id,
                    KnowledgeChunkMutationCommand.model_validate(
                        {
                            "action": action,
                            "targets": [
                                {"chunkId": str(item.chunk_id), "expectedRevision": item.revision}
                                for item in before.items
                            ],
                        }
                    ),
                    uuid4(),
                )
                assert view.state == "queued"
                await publisher(parts).run_revision(view.operation_id)
                async with factory() as session:
                    assert (
                        await session.get(KnowledgeMutation, view.operation_id)
                    ).state == "applied"
                after = await service.list_chunks(
                    job.knowledge_base_id, job.document_id, KnowledgeChunkQuery()
                )
                assert after.version_id != before.version_id and after.version_id not in versions
                if action == "delete":
                    assert after.total == 0 and after.items == ()
                else:
                    assert after.total == before.total
                    assert all(item.enabled == (action == "enable") for item in after.items)
        finally:
            await engine.dispose()

    run(exercise())


def test_rebase_keeps_other_committed_targets_and_deletion_cleans_every_real_command_root(
    postgres_url, tmp_path, monkeypatch
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from src.modules.knowledge.artifacts.store import ArtifactIds
        from src.modules.knowledge.management import mutation_command_reference
        from src.modules.knowledge.schemas import KnowledgeChunkMutationCommand

        parts, deletion, _ = await deletion_setup(postgres_url, tmp_path)
        engine, factory, store, reader = parts[:4]
        try:
            job, _, manifest = await ingested(parts, tmp_path)
            revision = publisher(parts)
            first_id, second_id = manifest.blocks[0].block_id, uuid4()
            create_id = await submit(
                parts,
                job,
                KnowledgeChunkMutationCommand.model_validate(
                    {
                        "action": "create",
                        "create": {
                            "chunkId": str(second_id),
                            "content": {"kind": "text_chunk", "text": "original second"},
                        },
                    }
                ),
            )
            await revision.run_revision(create_id)
            late = await submit(parts, job, edit(second_id, "edit B"))
            async with operation_claim(factory, late) as acquired:
                assert acquired
                prepared = await revision._prepare(late)
                await revision._persist(prepared)
            early = await submit(parts, job, edit(first_id, "edit A"))
            await revision.run_revision(early)
            next_edit = await submit(parts, job, edit(first_id, "edit A again", 2))
            original_prepare = parts[9].coordinator.prepare
            raced = False

            async def race_again(*, operation_id, **kwargs):
                nonlocal raced
                if operation_id == late and not raced:
                    raced = True
                    await revision.run_revision(next_edit)
                return await original_prepare(operation_id=operation_id, **kwargs)

            monkeypatch.setattr(parts[9].coordinator, "prepare", race_again)
            await revision.run_revision(late)
            async with factory() as session:
                current = await current_canonical(session, job.document_id)
                bodies = [reader.read_body(r) for r in (await reader.load_manifest(current)).blocks]
                assert {b.block.block_id: b.block.text for b in bodies} == {
                    first_id: "edit A again",
                    second_id: "edit B",
                }
                operation = await session.get(KnowledgeMutation, late)
                assert operation.state == "applied"
                cp = (await load_operation_checkpoint(session, late)).checkpoint
                original_root = mutation_command_reference(operation).ids.version_id
                assert len(cp.candidate_history) >= 2 and original_root in cp.candidate_history
                roots = (*cp.candidate_history, operation.candidate_canonical_id)
            assert (
                await deletion.request_document_delete(job.knowledge_base_id, job.document_id)
            ).state == "deleted"
            for root in roots:
                assert not store.version_root(
                    ArtifactIds(job.knowledge_base_id, job.document_id, root)
                ).exists()
        finally:
            await engine.dispose()

    run(exercise())
