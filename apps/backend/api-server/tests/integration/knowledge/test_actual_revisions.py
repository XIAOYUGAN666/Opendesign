from __future__ import annotations

import asyncio
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy import select

from src.modules.knowledge import crud
from src.modules.knowledge.enums import IngestionStage
from src.modules.knowledge.ingestion.checkpoints import load_operation_checkpoint
from src.modules.knowledge.ingestion.stages.embed import EmbeddingRecoveryCache
from src.modules.knowledge.ingestion.worker import KnowledgeWorker
from src.modules.knowledge.management import mutation_command_reference
from src.modules.knowledge.models import (
    CanonicalRevision,
    KnowledgeDocument,
    KnowledgeGenerationCatalog,
    KnowledgeIngestionJob,
    KnowledgeMutation,
)
from src.modules.knowledge.schemas import (
    KnowledgeChunkMutationCommand,
    KnowledgeDocumentBatchCommand,
    KnowledgeDocumentPatch,
    KnowledgeImageIntakeRequest,
)
from tests.integration.knowledge.test_actual_ingestion import accept, setup
from tests.integration.knowledge.test_canonical_catalog import config, run


class Queue:
    def __init__(self):
        self.ids = []

    async def enqueue(self, operation_id):
        self.ids.append(operation_id)


def publisher(parts):
    from src.modules.knowledge.revisions import KnowledgeRevisionPublisher

    _, factory, store, reader, writer, _, _, _, _, runner, _ = parts
    return KnowledgeRevisionPublisher(
        factory,
        store,
        writer,
        reader,
        runner.coordinator,
        runner.publication,
        profile=runner.profile,
        cache=EmbeddingRecoveryCache(store),
    )


async def ingested(parts, tmp_path, ordinal=0, *, page_label=None):
    _, factory, _, reader, _, _, _, _, service, _, pipeline = parts
    job_id = await accept(factory, service, tmp_path, ordinal, page_label=page_label)
    await pipeline.run(job_id)
    async with factory() as session:
        job = await session.get(KnowledgeIngestionJob, job_id)
        assert job.stage == IngestionStage.PUBLISHED
        canonical = await crud.current_canonical(session, job.document_id)
        manifest = await reader.load_manifest(canonical)
    return job, canonical, manifest


def edit(block_id, text, revision=1):
    return KnowledgeChunkMutationCommand.model_validate(
        {
            "action": "patch",
            "patch": {
                "chunkId": str(block_id),
                "expectedRevision": revision,
                "fields": {"text": text},
            },
        }
    )


async def submit(parts, job, value):
    service = replace(parts[8], worker=Queue())
    view = await service.submit_chunk_mutation(
        job.knowledge_base_id, job.document_id, value, uuid4()
    )
    return view.operation_id


def test_batch_visibility_admits_only_successes_and_noop_does_not_advance(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, _, _, _, _, _, service, _, _ = parts
        try:
            job, _, _ = await ingested(parts, tmp_path)
            service = replace(service, worker=Queue())
            other = uuid4()
            async with factory.begin() as session:
                session.add(
                    KnowledgeDocument(
                        id=other,
                        knowledge_base_id=job.knowledge_base_id,
                        source_kind="local_file",
                        source_identity_sha256="f" * 64,
                        display_name="other.pdf",
                        state="active",
                    )
                )
            request = KnowledgeDocumentBatchCommand.model_validate(
                {
                    "action": "disable",
                    "targets": [
                        {"documentId": str(job.document_id), "expectedRevision": 1},
                        {"documentId": str(other), "expectedRevision": 9},
                    ],
                }
            )
            view = await service.submit_document_batch(job.knowledge_base_id, request, uuid4())
            async with factory() as session:
                operation = await session.get(KnowledgeMutation, view.operation_id)
                assert operation.result_json["items"] == [
                    {"target_id": str(job.document_id), "state": "applied"},
                    {"target_id": str(other), "state": "conflict", "reason": "revision_conflict"},
                ]
                assert operation.result_json["membership"]["document_revisions"] == {
                    str(job.document_id): 2
                }
                assert (await session.get(KnowledgeDocument, other)).enabled is True
            await publisher(parts).run_metadata(view.operation_id)
            no_op = await service.patch_document(
                job.knowledge_base_id,
                job.document_id,
                KnowledgeDocumentPatch(expected_revision=2, enabled=False),
                uuid4(),
            )
            rename = await service.patch_document(
                job.knowledge_base_id,
                job.document_id,
                KnowledgeDocumentPatch(expected_revision=2, display_name="renamed.pdf"),
                uuid4(),
            )
            assert no_op.revision == 2 and rename.revision == 3
            async with factory() as session:
                assert (await session.get(KnowledgeMutation, view.operation_id)).state == "partial"
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.high_water_mark == 1 and catalog.revision == 2
        finally:
            await engine.dispose()

    run(exercise())


def test_actual_edit_keeps_source_and_uses_shared_generation(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, reader, _, mineru, _, vectors, _, _, _ = parts
        try:
            job, initial, manifest = await ingested(parts, tmp_path)
            operation_id = await submit(
                parts, job, edit(manifest.blocks[0].block_id, "Edited engineering statement")
            )
            await publisher(parts).run_revision(operation_id)
            async with factory() as session:
                operation = await session.get(KnowledgeMutation, operation_id)
                assert operation.state == "applied"
                current = await crud.current_canonical(session, job.document_id)
                assert current.id != initial.id
                assert current.source_revision_id == initial.source_revision_id
                assert current.parent_canonical_revision_id == initial.id
                assert current.mutation_id == operation_id
                body = reader.read_body((await reader.load_manifest(current)).blocks[0])
                assert body.block.text == "Edited engineering statement"
                assert body.revision == 2 and body.origin == "edited"
                assert body.prior_canonical_revision_id == initial.id
                checkpoint = (await load_operation_checkpoint(session, operation_id)).checkpoint
                assert checkpoint.publication_receipt is not None
                assert checkpoint.generation_reservation.representations_prepared
                assert checkpoint.generation_reservation.partitions
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.revision == 2
            assert mineru.submits == 1 and vectors.upserts == 2
        finally:
            await engine.dispose()

    run(exercise())


def test_visibility_admission_advances_hwm_once_then_reconciles(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, _, _, _, _, vectors, service, _, _ = parts
        try:
            job, initial, _ = await ingested(parts, tmp_path)
            queue = Queue()
            service = replace(service, worker=queue)
            key = uuid4()
            patch = KnowledgeDocumentPatch(expected_revision=1, enabled=False)
            first = await service.patch_document(job.knowledge_base_id, job.document_id, patch, key)
            assert first.enabled is False and first.revision == 2
            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.high_water_mark == 1 and catalog.revision == 1
                operation = await session.scalar(
                    select(KnowledgeMutation).where(KnowledgeMutation.idempotency_key == key)
                )
                assert operation.state == "queued"
                assert operation.result_json["membership"] == {
                    "ready": True,
                    "high_water_mark": 1,
                    "document_revisions": {str(job.document_id): 2},
                }
                operation_id = operation.id
            assert queue.ids == [operation_id]
            assert (
                await service.patch_document(job.knowledge_base_id, job.document_id, patch, key)
                == first
            )
            await publisher(parts).run_metadata(operation_id)
            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.high_water_mark == 1 and catalog.revision == 2
                assert (await crud.current_canonical(session, job.document_id)).id == initial.id
                operation = await session.get(KnowledgeMutation, operation_id)
                assert operation.state == "applied"
                reservation = (await load_operation_checkpoint(session, operation_id)).checkpoint
                assert reservation.generation_reservation.indexed_canonical_revision_ids == ()
                assert catalog.current_generation_id not in vectors.points
                assert vectors.upserts == 1
                assert (await session.get(KnowledgeDocument, job.document_id)).enabled is False
        finally:
            await engine.dispose()

    run(exercise())


def test_metadata_startup_recovery_dispatches_same_admitted_operation(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, _, _, _, _, _, service, _, pipeline = parts
        worker = None
        try:
            job, _, _ = await ingested(parts, tmp_path)
            service = replace(service, worker=Queue())
            await service.patch_document(
                job.knowledge_base_id,
                job.document_id,
                KnowledgeDocumentPatch(expected_revision=1, enabled=False),
                uuid4(),
            )
            worker = KnowledgeWorker(
                pipeline,
                session_factory=factory,
                concurrency=1,
                revision_publisher=publisher(parts),
                document_batch_runner=service.run_document_batch,
            )
            await worker.start()
            assert await worker.recover_nonterminal() == 0
            await worker.wait_idle()
            async with factory() as session:
                operation = await session.scalar(select(KnowledgeMutation))
                assert operation.state == "applied"
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.high_water_mark == 1 and catalog.revision == 2
        finally:
            if worker:
                await worker.stop()
            await engine.dispose()

    run(exercise())


class Crash(BaseException):
    pass


def test_concurrent_patch_receipt_wins_over_later_preflight_failure(
    postgres_url, tmp_path, monkeypatch
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from src.modules.knowledge.service import KnowledgeService

        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, _, _, _, _, _, service, _, _ = parts
        first = second = None
        entered, other_entered, release, committed = (asyncio.Event() for _ in range(4))
        try:
            job, _, _ = await ingested(parts, tmp_path)
            service = replace(service, worker=Queue())
            original = KnowledgeService.get_document
            calls = 0

            async def overlap(owner, *args, **kwargs):
                nonlocal calls
                calls += 1
                if calls == 1:
                    result = await original(owner, *args, **kwargs)
                    entered.set()
                    await release.wait()
                    return result
                other_entered.set()
                await committed.wait()
                raise ValueError("synthetic artifact verification failure")

            monkeypatch.setattr(KnowledgeService, "get_document", overlap)
            request = KnowledgeDocumentPatch(expected_revision=1, enabled=False)
            key = uuid4()
            first = asyncio.create_task(
                service.patch_document(job.knowledge_base_id, job.document_id, request, key)
            )
            await asyncio.wait_for(entered.wait(), 10)
            second = asyncio.create_task(
                service.patch_document(job.knowledge_base_id, job.document_id, request, key)
            )
            await asyncio.wait_for(other_entered.wait(), 10)
            release.set()
            receipt = await first
            committed.set()
            assert await second == receipt
            async with factory() as session:
                assert (await session.get(KnowledgeGenerationCatalog, 1)).high_water_mark == 1
                assert len((await session.scalars(select(KnowledgeMutation))).all()) == 1
        finally:
            release.set()
            committed.set()
            await asyncio.gather(
                *(task for task in (first, second) if task), return_exceptions=True
            )
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("change", ["canonical", "metadata"])
def test_chunk_admission_refreezes_changed_observation_before_reservation(
    postgres_url, tmp_path, monkeypatch, change
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from src.modules.knowledge import service as service_module
        from src.modules.knowledge.exceptions import KnowledgeRevisionConflict

        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, _, _, _, _, _, service, _, _ = parts
        pending = None
        entered, release = asyncio.Event(), asyncio.Event()
        try:
            job, _, manifest = await ingested(parts, tmp_path)
            service = replace(service, worker=Queue())
            original = service_module.prepare_chunk_mutation
            attempts = 0

            async def pause(*args, **kwargs):
                nonlocal attempts
                target = kwargs["command"].patch.fields.get("text") == "pending admission"
                if target:
                    attempts += 1
                result = await original(*args, **kwargs)
                if target and attempts == 1:
                    entered.set()
                    await release.wait()
                return result

            monkeypatch.setattr(service_module, "prepare_chunk_mutation", pause)
            key = uuid4()
            pending = asyncio.create_task(
                service.submit_chunk_mutation(
                    job.knowledge_base_id,
                    job.document_id,
                    edit(manifest.blocks[0].block_id, "pending admission"),
                    key,
                )
            )
            await asyncio.wait_for(entered.wait(), 10)
            if change == "canonical":
                winner = await submit(parts, job, edit(manifest.blocks[0].block_id, "winner"))
                await publisher(parts).run_revision(winner)
            else:
                await service.patch_document(
                    job.knowledge_base_id,
                    job.document_id,
                    KnowledgeDocumentPatch(
                        expected_revision=1, display_name="renamed while verifying.pdf"
                    ),
                    uuid4(),
                )
            release.set()
            if change == "canonical":
                with pytest.raises(KnowledgeRevisionConflict):
                    await pending
                async with factory() as session:
                    assert (
                        await session.scalar(
                            select(KnowledgeMutation).where(
                                KnowledgeMutation.idempotency_key == key
                            )
                        )
                        is None
                    )
            else:
                result = await pending
                assert result.state == "queued"
                async with factory() as session:
                    assert (await session.get(KnowledgeDocument, job.document_id)).revision == 2
            assert attempts == 2
        finally:
            release.set()
            if pending:
                await asyncio.gather(pending, return_exceptions=True)
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("change", ["canonical", "metadata"])
def test_patch_response_refreezes_parent_and_refuses_changed_document_revision(
    postgres_url, tmp_path, monkeypatch, change
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from src.modules.knowledge.exceptions import KnowledgeRevisionConflict
        from src.modules.knowledge.service import KnowledgeService

        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, _, _, _, _, _, service, _, _ = parts
        pending = None
        entered, release = asyncio.Event(), asyncio.Event()
        try:
            job, _, manifest = await ingested(parts, tmp_path)
            service = replace(service, worker=Queue())
            original = KnowledgeService.get_document

            async def pause(owner, *args, **kwargs):
                result = await original(owner, *args, **kwargs)
                if not entered.is_set():
                    entered.set()
                    await release.wait()
                return result

            monkeypatch.setattr(KnowledgeService, "get_document", pause)
            key = uuid4()
            request = KnowledgeDocumentPatch(expected_revision=1, enabled=False)
            pending = asyncio.create_task(
                service.patch_document(job.knowledge_base_id, job.document_id, request, key)
            )
            await asyncio.wait_for(entered.wait(), 10)
            if change == "canonical":
                await publisher(parts).run_revision(
                    await submit(parts, job, edit(manifest.blocks[0].block_id, "new parent"))
                )
            else:
                await service.patch_document(
                    job.knowledge_base_id,
                    job.document_id,
                    KnowledgeDocumentPatch(
                        expected_revision=1, display_name="concurrent rename.pdf"
                    ),
                    uuid4(),
                )
            release.set()
            if change == "canonical":
                result = await pending
                async with factory() as session:
                    current = await crud.current_canonical(session, job.document_id)
                    assert result.current_version_id == current.id
                    assert (await session.get(KnowledgeGenerationCatalog, 1)).high_water_mark == 1

                async def no_verification(*args, **kwargs):
                    raise AssertionError("receipt replay reopened document artifacts")

                monkeypatch.setattr(KnowledgeService, "get_document", no_verification)
                assert (
                    await service.patch_document(
                        job.knowledge_base_id, job.document_id, request, key
                    )
                    == result
                )
            else:
                with pytest.raises(KnowledgeRevisionConflict):
                    await pending
                async with factory() as session:
                    document = await session.get(KnowledgeDocument, job.document_id)
                    assert document.enabled is True and document.revision == 2
                    assert (await session.get(KnowledgeGenerationCatalog, 1)).high_water_mark == 0
                    assert (
                        await session.scalar(
                            select(KnowledgeMutation).where(
                                KnowledgeMutation.idempotency_key == key
                            )
                        )
                        is None
                    )
        finally:
            release.set()
            if pending:
                await asyncio.gather(pending, return_exceptions=True)
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("flow", ["chunk", "metadata"])
def test_paused_admission_verification_does_not_hold_catalog_or_owner_locks(
    postgres_url, tmp_path, monkeypatch, flow
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from src.modules.knowledge.representation.canonical import CanonicalReader

        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, _, _, _, _, _, service, _, _ = parts
        pending = publication = None
        entered, release = asyncio.Event(), asyncio.Event()
        try:
            first, canonical, manifest = await ingested(parts, tmp_path)
            second, _, _ = await ingested(parts, tmp_path, 1)
            service = replace(service, worker=Queue())
            method = "load_manifest" if flow == "chunk" else "load_read_manifest"
            original = getattr(CanonicalReader, method)

            async def pause(reader, value):
                if value.id == canonical.id and not entered.is_set():
                    entered.set()
                    await release.wait()
                return await original(reader, value)

            monkeypatch.setattr(CanonicalReader, method, pause)
            if flow == "chunk":
                pending = asyncio.create_task(
                    service.submit_chunk_mutation(
                        first.knowledge_base_id,
                        first.document_id,
                        edit(manifest.blocks[0].block_id, "verified outside locks"),
                        uuid4(),
                    )
                )
            else:
                pending = asyncio.create_task(
                    service.patch_document(
                        first.knowledge_base_id,
                        first.document_id,
                        KnowledgeDocumentPatch(expected_revision=1, enabled=False),
                        uuid4(),
                    )
                )
            await asyncio.wait_for(entered.wait(), 10)

            async def unrelated():
                await service.patch_document(
                    second.knowledge_base_id,
                    second.document_id,
                    KnowledgeDocumentPatch(expected_revision=1, enabled=False),
                    uuid4(),
                )
                async with factory() as session:
                    operation_id = (
                        await session.scalar(
                            select(KnowledgeMutation).where(
                                KnowledgeMutation.document_id == second.document_id
                            )
                        )
                    ).id
                await publisher(parts).run_metadata(operation_id)

            publication = asyncio.create_task(unrelated())
            completed = True
            try:
                await asyncio.wait_for(asyncio.shield(publication), 10)
            except TimeoutError:
                completed = False
            finally:
                release.set()
            await pending
            await publication
            assert completed, "unrelated catalog publication waited on admission file verification"
        finally:
            release.set()
            await asyncio.gather(
                *(task for task in (pending, publication) if task), return_exceptions=True
            )
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("invalidation", ["cancel", "candidate"])
@pytest.mark.parametrize("boundary", ["resolution", "later_guard_read", "guard_cleanup"])
def test_invalidation_during_resolution_stops_before_canonical_file_effect(
    postgres_url, tmp_path, monkeypatch, invalidation, boundary
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from sqlalchemy.ext.asyncio import AsyncSession

        from src.modules.knowledge.artifacts.store import _filesystem_path
        from src.modules.knowledge.models import KnowledgeBase

        parts = await setup(postgres_url, tmp_path)
        engine, factory, store, _, writer, _, provider, vectors, _, _, _ = parts
        task = None
        entered, release = asyncio.Event(), asyncio.Event()
        try:
            job, _, manifest = await ingested(parts, tmp_path)
            operation_id = await submit(
                parts, job, edit(manifest.blocks[0].block_id, "must never materialize")
            )
            async with factory() as session:
                reserved = (
                    await session.get(KnowledgeMutation, operation_id)
                ).candidate_canonical_id
            root = _filesystem_path(
                store.root
                / "artifacts"
                / str(job.knowledge_base_id)
                / str(job.document_id)
                / str(reserved)
            )
            before = {str(path.relative_to(root)) for path in root.rglob("*") if path.is_file()}
            counts = provider.calls, vectors.upserts
            revision = publisher(parts)
            resolve = revision._manual_assets

            async def pause(*args, **kwargs):
                result = await resolve(*args, **kwargs)
                entered.set()
                await release.wait()
                return result

            if boundary == "resolution":
                monkeypatch.setattr(revision, "_manual_assets", pause)
            else:
                guard = revision._require_current_candidate
                get, execute, close = AsyncSession.get, AsyncSession.execute, AsyncSession.close
                guard_task = None
                guard_sessions = set()

                async def guarded(*args, **kwargs):
                    nonlocal guard_task
                    guard_task = asyncio.current_task()
                    try:
                        return await guard(*args, **kwargs)
                    finally:
                        guard_task = None

                async def before_scope_read(session):
                    if guard_task is not asyncio.current_task():
                        return
                    guard_sessions.add(session)
                    if boundary == "later_guard_read" and not entered.is_set():
                        entered.set()
                        await release.wait()

                async def pause_get(session, entity, *args, **kwargs):
                    if entity in {KnowledgeBase, KnowledgeDocument}:
                        await before_scope_read(session)
                    return await get(session, entity, *args, **kwargs)

                async def pause_execute(session, statement, *args, **kwargs):
                    if any(
                        column.get("entity") is KnowledgeBase
                        for column in getattr(statement, "column_descriptions", ())
                    ):
                        await before_scope_read(session)
                    return await execute(session, statement, *args, **kwargs)

                async def pause_close(session):
                    if (
                        boundary == "guard_cleanup"
                        and session in guard_sessions
                        and not entered.is_set()
                    ):
                        entered.set()
                        await release.wait()
                    return await close(session)

                # The old guard had already accepted the operation before its
                # later scope read. A coherent guard observes all owners together.
                monkeypatch.setattr(revision, "_require_current_candidate", guarded)
                monkeypatch.setattr(AsyncSession, "get", pause_get)
                monkeypatch.setattr(AsyncSession, "execute", pause_execute)
                monkeypatch.setattr(AsyncSession, "close", pause_close)
            materialize = writer.materialize
            writes = 0

            def observe(*args, **kwargs):
                nonlocal writes
                writes += 1
                return materialize(*args, **kwargs)

            monkeypatch.setattr(writer, "materialize", observe)
            task = asyncio.create_task(revision.run_revision(operation_id))
            await asyncio.wait_for(entered.wait(), 10)
            writes_at_invalidation = writes
            if boundary == "guard_cleanup":
                # Effects that already started under the claim may finish; no
                # new materialization may start after an awaited cleanup gap.
                before = {str(path.relative_to(root)) for path in root.rglob("*") if path.is_file()}
            async with factory.begin() as session:
                operation = await session.get(KnowledgeMutation, operation_id, with_for_update=True)
                if invalidation == "cancel":
                    operation.state = "failed"
                else:
                    operation.candidate_canonical_id = uuid4()
            release.set()
            await task
            assert writes == writes_at_invalidation
            if boundary != "guard_cleanup":
                assert writes == 0
            assert {
                str(path.relative_to(root)) for path in root.rglob("*") if path.is_file()
            } == before
            assert (provider.calls, vectors.upserts) == counts
            async with factory() as session:
                assert await session.get(CanonicalRevision, reserved) is None
        finally:
            release.set()
            if task:
                await asyncio.gather(task, return_exceptions=True)
            await engine.dispose()

    run(exercise())


def test_patch_receipt_contains_head_published_between_version_list_and_head_read(
    postgres_url, tmp_path, monkeypatch
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, _, _, _, _, _, service, _, _ = parts
        task = None
        entered, release = asyncio.Event(), asyncio.Event()
        try:
            job, initial, manifest = await ingested(parts, tmp_path)
            winner = await submit(parts, job, edit(manifest.blocks[0].block_id, "new head"))
            service = replace(service, worker=Queue())
            list_rows = type(service)._list_version_rows

            async def pause(instance, session, document_id):
                rows = await list_rows(instance, session, document_id)
                if asyncio.current_task() is task and not entered.is_set():
                    entered.set()
                    await release.wait()
                return rows

            monkeypatch.setattr(type(service), "_list_version_rows", pause)
            key = uuid4()
            request = KnowledgeDocumentPatch(expected_revision=1, display_name="coherent.pdf")
            task = asyncio.create_task(
                service.patch_document(job.knowledge_base_id, job.document_id, request, key)
            )
            await asyncio.wait_for(entered.wait(), 10)
            await publisher(parts).run_revision(winner)
            async with factory() as session:
                new_head = await crud.current_canonical(session, job.document_id)
                assert new_head.id != initial.id
            release.set()
            response = await task
            replay = await service.patch_document(
                job.knowledge_base_id, job.document_id, request, key
            )
            assert response.current_version_id == replay.current_version_id == new_head.id
            assert {version.id for version in response.versions} == {initial.id, new_head.id}
            assert replay == response
            async with factory() as session:
                receipt = await session.scalar(
                    select(KnowledgeMutation).where(KnowledgeMutation.idempotency_key == key)
                )
                stored = receipt.result_json["document"]
                assert stored["current_version_id"] == str(new_head.id)
                assert str(new_head.id) in {version["id"] for version in stored["versions"]}
        finally:
            release.set()
            if task:
                await asyncio.gather(task, return_exceptions=True)
            await engine.dispose()

    run(exercise())


def test_manual_declared_source_links_roundtrip_without_claiming_actual_pixels(
    postgres_url, tmp_path
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from src.modules.knowledge.management import body_view

        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, reader, _, _, _, _, _, _, _ = parts
        try:
            job, _, _ = await ingested(parts, tmp_path)
            block_id = uuid4()
            request = KnowledgeChunkMutationCommand.model_validate(
                {
                    "action": "create",
                    "create": {
                        "chunkId": str(block_id),
                        "content": {"kind": "text_chunk", "text": "user-authored statement"},
                        "sourceLinks": [
                            {
                                "pageIndex": 0,
                                "bbox": [0, 0, 0.5, 0.5],
                                "coordinateSpace": "normalized_1",
                            },
                            {
                                "pageIndex": 0,
                                "bbox": [1, 2, 15, 20],
                                "coordinateSpace": "page_points",
                            },
                        ],
                    },
                }
            )
            operation_id = await submit(parts, job, request)
            await publisher(parts).run_revision(operation_id)
            async with factory() as session:
                assert (await session.get(KnowledgeMutation, operation_id)).state == "applied"
                current = await crud.current_canonical(session, job.document_id)
                manifest = await reader.load_manifest(current)
                body = reader.read_body(next(r for r in manifest.blocks if r.block_id == block_id))
                assert body.location.kind == "unknown"
                projected = body_view(body, document_id=job.document_id, ordinal=1)
                assert projected.source_links == request.create.source_links
                assert len(body.declared_locations) == 2
            # A later edit must carry all declared anchors through the shared bridge.
            second = await submit(parts, job, edit(block_id, "revised manual statement"))
            await publisher(parts).run_revision(second)
            async with factory() as session:
                current = await crud.current_canonical(session, job.document_id)
                manifest = await reader.load_manifest(current)
                body = reader.read_body(next(r for r in manifest.blocks if r.block_id == block_id))
                assert body.location.kind == "unknown"
                assert (
                    body_view(body, document_id=job.document_id, ordinal=1).source_links
                    == request.create.source_links
                )
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize(
    "anchor",
    [
        {"pageIndex": 99},
        {"pageIndex": 0, "bbox": [0, 0, 1000, 1000], "coordinateSpace": "page_points"},
        {"pageIndex": 0, "bbox": [0, 0, 0, 0], "coordinateSpace": "normalized_1"},
    ],
)
def test_manual_source_link_admission_refuses_unverified_anchor(postgres_url, tmp_path, anchor):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from src.modules.knowledge.exceptions import KnowledgeChunkContentInvalid

        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, _, _, _, provider, vectors, _, _, _ = parts
        try:
            job, _, _ = await ingested(parts, tmp_path)
            request = KnowledgeChunkMutationCommand.model_validate(
                {
                    "action": "create",
                    "create": {
                        "chunkId": str(uuid4()),
                        "content": {"kind": "text_chunk", "text": "invalid annotation"},
                        "sourceLinks": [anchor],
                    },
                }
            )
            counts = provider.calls, vectors.upserts
            with pytest.raises(KnowledgeChunkContentInvalid):
                await submit(parts, job, request)
            async with factory() as session:
                assert (await session.scalars(select(KnowledgeMutation))).all() == []
            assert (provider.calls, vectors.upserts) == counts
        finally:
            await engine.dispose()

    run(exercise())


def test_committed_revision_startup_cleans_only_trusted_cache_receipts(
    postgres_url, tmp_path, monkeypatch
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts = await setup(postgres_url, tmp_path)
        engine, factory, store, _, _, _, provider, _, _, _, pipeline = parts
        worker = None
        try:
            job, _, manifest = await ingested(parts, tmp_path)
            operation_id = await submit(
                parts, job, edit(manifest.blocks[0].block_id, "commit before cleanup")
            )
            revision = publisher(parts)
            original = revision._cleanup

            async def stop(operation_id):
                raise Crash()

            monkeypatch.setattr(revision, "_cleanup", stop)
            with pytest.raises(Crash):
                await revision.run_revision(operation_id)
            monkeypatch.setattr(revision, "_cleanup", original)
            orphan = (
                store.root / "staging" / str(operation_id) / "embedding-batches" / "orphan.json"
            )
            orphan.parent.mkdir(parents=True, exist_ok=True)
            orphan.write_bytes(b"unrecorded recovery evidence")
            calls = provider.calls
            worker = KnowledgeWorker(pipeline, session_factory=factory, revision_publisher=revision)
            await worker.start()
            assert await worker.recover_nonterminal() == 0
            await worker.wait_idle()
            assert provider.calls == calls
            assert list(orphan.parent.glob("*.json")) == [orphan]
            assert await worker.recover_nonterminal() == 0
            async with factory() as session:
                assert (await session.get(KnowledgeGenerationCatalog, 1)).revision == 2
        finally:
            if worker:
                await worker.stop()
            await engine.dispose()

    run(exercise())


def test_two_independent_base_edits_refreeze_and_keep_both_heads(
    postgres_url, tmp_path, monkeypatch
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, reader, _, _, _, _, _, _, _ = parts
        try:
            first, _, a = await ingested(parts, tmp_path)
            second, _, b = await ingested(parts, tmp_path, 1)
            ids = [
                await submit(parts, first, edit(a.blocks[0].block_id, "base A edit")),
                await submit(parts, second, edit(b.blocks[0].block_id, "base B edit")),
            ]
            revision = publisher(parts)
            original = revision.coordinator.index
            entered, release = set(), asyncio.Event()

            async def overlap(**kwargs):
                result = await original(**kwargs)
                operation_id = kwargs["operation_id"]
                if operation_id not in entered:
                    entered.add(operation_id)
                    if len(entered) == 2:
                        release.set()
                    await asyncio.wait_for(release.wait(), 20)
                return result

            monkeypatch.setattr(revision.coordinator, "index", overlap)
            await asyncio.gather(*(revision.run_revision(operation_id) for operation_id in ids))
            async with factory() as session:
                assert [
                    (await session.get(KnowledgeMutation, operation_id)).state
                    for operation_id in ids
                ] == ["applied", "applied"]
                for job, text in ((first, "base A edit"), (second, "base B edit")):
                    current = await crud.current_canonical(session, job.document_id)
                    body = reader.read_body((await reader.load_manifest(current)).blocks[0])
                    assert body.block.text == text
                assert (await session.get(KnowledgeGenerationCatalog, 1)).revision == 4
        finally:
            await engine.dispose()

    run(exercise())


def test_rebased_chunk_batch_reports_conflict_without_overwriting_concurrent_target(
    postgres_url, tmp_path
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, reader, _, _, _, _, _, _, _ = parts
        try:
            job, _, manifest = await ingested(parts, tmp_path)
            revision = publisher(parts)
            second_id = uuid4()
            create = KnowledgeChunkMutationCommand.model_validate(
                {
                    "action": "create",
                    "create": {
                        "chunkId": str(second_id),
                        "content": {"kind": "text_chunk", "text": "second"},
                    },
                }
            )
            await revision.run_revision(await submit(parts, job, create))
            first_id = manifest.blocks[0].block_id
            batch = KnowledgeChunkMutationCommand.model_validate(
                {
                    "action": "disable",
                    "targets": [
                        {"chunkId": str(first_id), "expectedRevision": 1},
                        {"chunkId": str(second_id), "expectedRevision": 1},
                    ],
                }
            )
            batch_id = await submit(parts, job, batch)
            await revision.run_revision(
                await submit(parts, job, edit(first_id, "concurrent winner"))
            )
            await revision.run_revision(batch_id)
            async with factory() as session:
                operation = await session.get(KnowledgeMutation, batch_id)
                assert operation.state == "partial"
                assert {i["target_id"]: i["state"] for i in operation.result_json["items"]} == {
                    str(first_id): "conflict",
                    str(second_id): "applied",
                }
                current = await crud.current_canonical(session, job.document_id)
                bodies = {
                    r.block_id: reader.read_body(r)
                    for r in (await reader.load_manifest(current)).blocks
                }
                assert (
                    bodies[first_id].block.text == "concurrent winner"
                    and bodies[first_id].enabled is True
                )
                assert bodies[second_id].enabled is False
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("failure", ["renamed", "index_failed"])
def test_disabled_admission_proof_remains_usable_after_reconciliation_failure(
    postgres_url, tmp_path, monkeypatch, failure
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from src.modules.knowledge.enums import KnowledgeErrorCategory
        from src.modules.knowledge.integrations.qdrant import QdrantIntegrationError

        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, _, _, _, _, _, service, _, _ = parts
        try:
            first, initial, _ = await ingested(parts, tmp_path)
            second, _, manifest = await ingested(parts, tmp_path, 1)
            service = replace(service, worker=Queue())
            await service.patch_document(
                first.knowledge_base_id,
                first.document_id,
                KnowledgeDocumentPatch(expected_revision=1, enabled=False),
                uuid4(),
            )
            async with factory() as session:
                visibility_id = (await session.scalar(select(KnowledgeMutation))).id
            revision = publisher(parts)
            if failure == "renamed":
                await service.patch_document(
                    first.knowledge_base_id,
                    first.document_id,
                    KnowledgeDocumentPatch(expected_revision=2, display_name="renamed.pdf"),
                    uuid4(),
                )
                await revision.run_metadata(visibility_id)
                terminal = "conflict"
            else:
                original = revision.coordinator.index

                async def fail(**kwargs):
                    raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_UNAVAILABLE)

                monkeypatch.setattr(revision.coordinator, "index", fail)
                await revision.run_metadata(visibility_id)
                monkeypatch.setattr(revision.coordinator, "index", original)
                terminal = "failed"
            async with factory() as session:
                assert (await session.get(KnowledgeMutation, visibility_id)).state == terminal
            operation_id = await submit(
                parts, second, edit(manifest.blocks[0].block_id, "independent edit succeeds")
            )
            await revision.run_revision(operation_id)
            async with factory() as session:
                assert (await session.get(KnowledgeMutation, operation_id)).state == "applied"
                assert (await crud.current_canonical(session, first.document_id)).id == initial.id
                assert (await session.get(KnowledgeDocument, first.document_id)).enabled is False
        finally:
            await engine.dispose()

    run(exercise())


def test_explicit_rollback_dispatch_and_stale_hwm_refusal(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from src.modules.knowledge.artifacts.manifest import GenerationManifest
        from src.modules.knowledge.management import command_hash
        from src.modules.knowledge.models import IndexGeneration
        from src.modules.knowledge.publication import GenerationRollbackIntent

        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, _, _, _, provider, _, service, _, pipeline = parts
        worker = None
        try:
            job, _, manifest = await ingested(parts, tmp_path)
            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                target = await session.get(IndexGeneration, catalog.current_generation_id)
                retained = GenerationManifest.model_validate(target.manifest_json)
            revision = publisher(parts)
            await revision.run_revision(
                await submit(parts, job, edit(manifest.blocks[0].block_id, "new head"))
            )

            async def admit(expected):
                intent = GenerationRollbackIntent(
                    generation_id=retained.generation_id,
                    manifest_sha256=retained.sha256,
                    expected_catalog_revision=expected,
                    high_water_mark=0,
                )
                operation_id = uuid4()
                async with factory.begin() as session:
                    session.add(
                        KnowledgeMutation(
                            id=operation_id,
                            knowledge_base_id=job.knowledge_base_id,
                            document_id=job.document_id,
                            idempotency_key=uuid4(),
                            command_sha256=command_hash(intent.model_dump(mode="json")),
                            command_json=intent.model_dump(mode="json"),
                            expected_revisions_json={},
                            state="queued",
                        )
                    )
                return operation_id

            operation_id = await admit(2)
            calls = provider.calls
            worker = KnowledgeWorker(pipeline, session_factory=factory, revision_publisher=revision)
            await worker.start()
            await worker.enqueue(operation_id)
            await worker.wait_idle()
            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert (
                    catalog.revision == 3
                    and catalog.current_generation_id == retained.generation_id
                )
                operation = await session.get(KnowledgeMutation, operation_id)
                assert operation.state == "applied"
                assert (
                    await load_operation_checkpoint(session, operation_id)
                ).checkpoint.publication_receipt.intent == "rollback"
            assert provider.calls == calls
            await ingested(parts, tmp_path, 1)
            async with factory() as session:
                newer = (await session.get(KnowledgeGenerationCatalog, 1)).current_generation_id
            await revision.run_rollback(operation_id)
            async with factory() as session:
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id == newer
            stale = await admit(4)
            service = replace(service, worker=Queue())
            await service.patch_document(
                job.knowledge_base_id,
                job.document_id,
                KnowledgeDocumentPatch(expected_revision=1, enabled=False),
                uuid4(),
            )
            await revision.run_rollback(stale)
            async with factory() as session:
                assert (await session.get(KnowledgeMutation, stale)).state == "conflict"
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id == newer
        finally:
            if worker:
                await worker.stop()
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("state", ["processing", "failed"])
def test_edit_uses_valid_accepted_head_during_unsuccessful_new_attempt(
    postgres_url, tmp_path, state
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, _, _, _, _, _, _, _, _ = parts
        try:
            job, initial, manifest = await ingested(parts, tmp_path)
            async with factory.begin() as session:
                (await session.get(KnowledgeDocument, job.document_id)).state = state
            operation_id = await submit(
                parts, job, edit(manifest.blocks[0].block_id, "accepted parent remains editable")
            )
            await publisher(parts).run_revision(operation_id)
            async with factory() as session:
                assert (await session.get(KnowledgeMutation, operation_id)).state == "applied"
                assert (
                    await crud.current_canonical(session, job.document_id)
                ).parent_canonical_revision_id == initial.id
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("failure", ["typed", "unexpected"])
def test_failed_chunk_index_never_reports_applied_targets(
    postgres_url, tmp_path, monkeypatch, failure
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from src.modules.knowledge.enums import KnowledgeErrorCategory
        from src.modules.knowledge.integrations.qdrant import QdrantIntegrationError

        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, _, _, _, _, vectors, _, _, _ = parts
        try:
            job, initial, manifest = await ingested(parts, tmp_path)
            operation_id = await submit(
                parts, job, edit(manifest.blocks[0].block_id, "failed edit")
            )

            async def fail(*args, **kwargs):
                if failure == "unexpected":
                    raise RuntimeError("private-provider-token=do-not-expose")
                raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_UNAVAILABLE)

            monkeypatch.setattr(vectors, "upsert_representations", fail)
            await publisher(parts).run_revision(operation_id)
            async with factory() as session:
                operation = await session.get(KnowledgeMutation, operation_id)
                assert operation.state == "failed"
                assert [i["state"] for i in operation.result_json["items"]] == ["failed"]
                assert "private-provider-token" not in str(operation.result_json)
                assert (await crud.current_canonical(session, job.document_id)).id == initial.id
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("invalidation", ["candidate", "cancel"])
def test_stale_mutation_attempt_stops_after_external_return(
    postgres_url, tmp_path, monkeypatch, invalidation
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, _, _, _, provider, vectors, _, _, _ = parts
        try:
            job, initial, manifest = await ingested(parts, tmp_path)
            operation_id = await submit(
                parts, job, edit(manifest.blocks[0].block_id, "invalidated edit")
            )
            counts = provider.calls, vectors.upserts
            original = provider.embed_text
            changed = False

            async def invalidate(*args, **kwargs):
                nonlocal changed
                result = await original(*args, **kwargs)
                if not changed:
                    changed = True
                    async with factory.begin() as session:
                        operation = await session.get(
                            KnowledgeMutation, operation_id, with_for_update=True
                        )
                        if invalidation == "candidate":
                            operation.candidate_canonical_id = uuid4()
                        else:
                            operation.state = "conflict"
                return result

            monkeypatch.setattr(provider, "embed_text", invalidate)
            await publisher(parts).run_revision(operation_id)
            assert (provider.calls, vectors.upserts) == (counts[0] + 1, counts[1])
            async with factory() as session:
                assert (await crud.current_canonical(session, job.document_id)).id == initial.id
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("asset_count", [1, 2])
def test_manual_image_create_binds_verified_intake_asset_to_canonical(
    postgres_url, tmp_path, asset_count
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from PIL import Image

        parts = await setup(postgres_url, tmp_path)
        engine, factory, store, reader, _, _, _, vectors, service, _, _ = parts
        try:
            job, initial, _ = await ingested(parts, tmp_path)
            image_path = tmp_path / "manual.png"
            data = BytesIO()
            Image.new("RGB", (20, 20), "red").save(data, format="PNG")
            image_path.write_bytes(data.getvalue())
            intake = await service.accept_chunk_image(
                job.knowledge_base_id,
                job.document_id,
                KnowledgeImageIntakeRequest(idempotency_key=uuid4(), selected_path=str(image_path)),
            )
            intakes = [intake]
            if asset_count == 2:
                second_path = tmp_path / "manual-second.png"
                data = BytesIO()
                Image.new("RGB", (20, 20), "blue").save(data, format="PNG")
                second_path.write_bytes(data.getvalue())
                intakes.append(
                    await service.accept_chunk_image(
                        job.knowledge_base_id,
                        job.document_id,
                        KnowledgeImageIntakeRequest(
                            idempotency_key=uuid4(), selected_path=str(second_path)
                        ),
                    )
                )
            block_id = uuid4()
            value = KnowledgeChunkMutationCommand.model_validate(
                {
                    "action": "create",
                    "create": {
                        "chunkId": str(block_id),
                        "content": {
                            "kind": "image",
                            "assetIds": [str(item.asset_id) for item in intakes],
                            "caption": "manual evidence",
                        },
                    },
                }
            )
            operation_id = await submit(parts, job, value)
            await publisher(parts).run_revision(operation_id)
            async with factory() as session:
                operation = await session.get(KnowledgeMutation, operation_id)
                assert operation.state == "applied"
                current = await crud.current_canonical(session, job.document_id)
                assert current.source_revision_id == initial.source_revision_id
                manifest = await reader.load_manifest(current)
                body = reader.read_body(next(r for r in manifest.blocks if r.block_id == block_id))
                assert body.origin == "manual" and body.mutation_id == operation_id
                assert body.block.captions == ("manual evidence",)
                assert len(body.block.asset_refs) == asset_count
                assert {ref.sha256 for ref in body.block.asset_refs} == {
                    item.sha256 for item in intakes
                }
                assert body.replacement_visual == body.block.asset_refs[0]
                asset = body.block.asset_refs[0]
                assert asset.sha256 == intake.sha256 and asset.size_bytes == intake.size_bytes
                assert any(a.relative_path == asset.relative_path for a in manifest.artifacts)
                assert "manifests/command.json" not in {a.relative_path for a in manifest.artifacts}
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert (
                    len(
                        [
                            unit
                            for unit in vectors.points[catalog.current_generation_id].values()
                            if unit.representation_kind == "region_visual"
                            and block_id in unit.canonical_block_ids
                        ]
                    )
                    == asset_count
                )
            assert image_path.is_file() and store.root.is_dir()
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize(
    "fault", ["materialize", "persist", "index", "ready", "publication", "committed"]
)
def test_revision_durable_crashes_recover_without_parser_or_duplicate_publish(
    postgres_url, tmp_path, monkeypatch, fault
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts = await setup(postgres_url, tmp_path)
        engine, factory, store, _, writer, mineru, provider, vectors, _, _, _ = parts
        try:
            job, initial, manifest = await ingested(parts, tmp_path)
            operation_id = await submit(
                parts, job, edit(manifest.blocks[0].block_id, "crash-safe edit")
            )
            revision = publisher(parts)
            owner, name = {
                "materialize": (writer, "materialize"),
                "persist": (revision, "_persist"),
                "index": (revision.coordinator, "index"),
                "ready": (revision.coordinator, "mark_ready"),
                "publication": (revision.publication, "publish_generation_in_transaction"),
                "committed": (revision, "_publish"),
            }[fault]
            original = getattr(owner, name)
            if fault == "materialize":

                def stop(*args, **kwargs):
                    original(*args, **kwargs)
                    raise Crash()
            else:

                async def stop(*args, **kwargs):
                    await original(*args, **kwargs)
                    raise Crash()

            monkeypatch.setattr(owner, name, stop)
            with pytest.raises(Crash):
                await revision.run_revision(operation_id)
            monkeypatch.setattr(owner, name, original)
            before = provider.calls
            await revision.run_revision(operation_id)
            async with factory() as session:
                operation = await session.get(KnowledgeMutation, operation_id)
                assert operation.state == "applied"
                current = await crud.current_canonical(session, job.document_id)
                assert current.id != initial.id
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.revision == 2
                assert (
                    await load_operation_checkpoint(session, operation_id)
                ).checkpoint.publication_receipt is not None
            if fault in {"index", "ready", "publication", "committed"}:
                assert provider.calls == before
            assert mineru.submits == 1
            assert vectors.upserts == 2
            assert not list(store.root.glob("staging/*/embedding-batches/*.json"))
            # Another publication cannot be undone by replaying the old receipt.
            await ingested(parts, tmp_path, 1)
            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                latest = catalog.current_generation_id
            await revision.run_revision(operation_id)
            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.revision == 3 and catalog.current_generation_id == latest
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("fault", ["before_write", "after_write", "tampered", "ready"])
def test_command_recovery_uses_original_trusted_measurements_before_external_effects(
    postgres_url, tmp_path, monkeypatch, fault
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from src.modules.knowledge import service as service_module

        parts = await setup(postgres_url, tmp_path)
        engine, factory, store, _, _, _, provider, vectors, service, _, _ = parts
        try:
            job, _, manifest = await ingested(parts, tmp_path)
            original = service_module.materialize_mutation_command

            def stop(*args, **kwargs):
                if fault != "before_write":
                    original(*args, **kwargs)
                raise Crash()

            key = uuid4()
            service = replace(service, worker=Queue())
            value = edit(manifest.blocks[0].block_id, "original authoritative command")
            if fault == "ready":
                view = await service.submit_chunk_mutation(
                    job.knowledge_base_id, job.document_id, value, key
                )
                operation_id = view.operation_id
            else:
                monkeypatch.setattr(service_module, "materialize_mutation_command", stop)
                with pytest.raises(Crash):
                    await service.submit_chunk_mutation(
                        job.knowledge_base_id, job.document_id, value, key
                    )
                monkeypatch.setattr(service_module, "materialize_mutation_command", original)
                async with factory() as session:
                    operation_id = (
                        await session.scalar(
                            select(KnowledgeMutation).where(
                                KnowledgeMutation.idempotency_key == key
                            )
                        )
                    ).id
            if fault == "tampered":
                async with factory() as session:
                    reference = mutation_command_reference(
                        await session.get(KnowledgeMutation, operation_id)
                    )
                # Use the store's actual verified address, without rediscovering a hash.
                with store.open_verified(reference) as stream:
                    trusted_path = stream.name
                Path(trusted_path).chmod(0o600)
                Path(trusted_path).write_bytes(b"tampered")
            counts = provider.calls, vectors.upserts
            await publisher(parts).run_revision(operation_id)
            async with factory() as session:
                operation = await session.get(KnowledgeMutation, operation_id)
                if fault in {"before_write", "tampered"}:
                    assert operation.state == "failed"
                    assert operation.error_category == "artifact_integrity_failed"
                    assert (provider.calls, vectors.upserts) == counts
                else:
                    assert operation.state == "applied"
                    assert operation.command_json["ready"] is True
                assert "original authoritative command" not in str(operation.command_json)
                assert "original authoritative command" not in str(operation.result_json)
        finally:
            await engine.dispose()

    run(exercise())


def test_disabled_head_is_retained_during_other_edit_and_reenabled_at_latest_canonical(
    postgres_url, tmp_path
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, _, _, _, _, _, service, _, _ = parts
        try:
            first, initial, first_manifest = await ingested(parts, tmp_path)
            second, _, second_manifest = await ingested(parts, tmp_path, 1)
            service = replace(service, worker=Queue())
            revision = publisher(parts)
            await service.patch_document(
                first.knowledge_base_id,
                first.document_id,
                KnowledgeDocumentPatch(expected_revision=1, enabled=False),
                uuid4(),
            )
            operation_id = await submit(
                parts, second, edit(second_manifest.blocks[0].block_id, "other base updated")
            )
            await revision.run_revision(operation_id)
            async with factory() as session:
                reservation = (
                    await load_operation_checkpoint(session, operation_id)
                ).checkpoint.generation_reservation
                assert len(reservation.canonical_map) == 2
                assert initial.id not in reservation.indexed_canonical_revision_ids
                assert (await crud.current_canonical(session, first.document_id)).id == initial.id
            operation_id = await submit(
                parts, first, edit(first_manifest.blocks[0].block_id, "newest disabled body")
            )
            await revision.run_revision(operation_id)
            async with factory() as session:
                newest = await crud.current_canonical(session, first.document_id)
                assert newest.id != initial.id
                reservation = (
                    await load_operation_checkpoint(session, operation_id)
                ).checkpoint.generation_reservation
                assert newest.id not in reservation.indexed_canonical_revision_ids
                assert (await session.get(KnowledgeDocument, first.document_id)).enabled is False
            await service.patch_document(
                first.knowledge_base_id,
                first.document_id,
                KnowledgeDocumentPatch(expected_revision=2, enabled=True),
                uuid4(),
            )
            async with factory() as session:
                operation = await session.scalar(
                    select(KnowledgeMutation).where(
                        KnowledgeMutation.command_json["scope"].as_string() == "document_patch",
                        KnowledgeMutation.command_json["enabled"].as_boolean().is_(True),
                    )
                )
                operation_id = operation.id
            await revision.run_metadata(operation_id)
            async with factory() as session:
                reservation = (
                    await load_operation_checkpoint(session, operation_id)
                ).checkpoint.generation_reservation
                assert newest.id in reservation.indexed_canonical_revision_ids
                assert (await crud.current_canonical(session, first.document_id)).id == newest.id
                assert (await session.get(KnowledgeGenerationCatalog, 1)).high_water_mark == 2
        finally:
            await engine.dispose()

    run(exercise())


def test_same_document_rebase_reapplies_original_command_and_preserves_other_chunk(
    postgres_url, tmp_path
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, reader, _, _, _, _, _, _, _ = parts
        try:
            job, _, manifest = await ingested(parts, tmp_path)
            revision = publisher(parts)
            second_id = uuid4()
            create = KnowledgeChunkMutationCommand.model_validate(
                {
                    "action": "create",
                    "create": {
                        "chunkId": str(second_id),
                        "content": {"kind": "text_chunk", "text": "original second"},
                    },
                }
            )
            create_id = await submit(parts, job, create)
            await revision.run_revision(create_id)
            first_id = manifest.blocks[0].block_id
            first = await submit(parts, job, edit(first_id, "edit A"))
            second = await submit(parts, job, edit(second_id, "edit B"))
            # Prepare both against the same head, then commit the first edit.
            async with crud.operation_claim(factory, second) as acquired:
                assert acquired
                prepared = await revision._prepare(second)
                await revision._persist(prepared)
            async with factory() as session:
                original_root = mutation_command_reference(
                    await session.get(KnowledgeMutation, second)
                ).ids.version_id
            await revision.run_revision(first)
            await revision.run_revision(second)
            async with factory() as session:
                current = await crud.current_canonical(session, job.document_id)
                bodies = [reader.read_body(r) for r in (await reader.load_manifest(current)).blocks]
                assert {b.block.block_id: b.block.text for b in bodies} == {
                    first_id: "edit A",
                    second_id: "edit B",
                }
                operation = await session.get(KnowledgeMutation, second)
                assert operation.state == "applied"
                checkpoint = (await load_operation_checkpoint(session, second)).checkpoint
                assert original_root in checkpoint.candidate_history
                assert checkpoint.command_reference.version_id == original_root
                assert mutation_command_reference(operation).ids.version_id == original_root
                assert operation.candidate_canonical_id != original_root
        finally:
            await engine.dispose()

    run(exercise())
