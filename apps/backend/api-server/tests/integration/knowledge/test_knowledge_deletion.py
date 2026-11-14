from __future__ import annotations

import asyncio
from dataclasses import replace
from io import BytesIO
from pathlib import PurePosixPath
from uuid import UUID, uuid4

import pytest
from alembic import command
from sqlalchemy import select

from src.modules.knowledge.artifacts.store import ArtifactIds
from src.modules.knowledge.crud import current_canonical
from src.modules.knowledge.deletion import KnowledgeDeletionCoordinator
from src.modules.knowledge.models import (
    CanonicalRevision,
    IndexGeneration,
    KnowledgeBase,
    KnowledgeDeletionJob,
    KnowledgeDocument,
    KnowledgeGenerationCatalog,
    KnowledgeIngestionJob,
    KnowledgeMutation,
)
from tests.integration.knowledge.test_actual_ingestion import Vectors, accept, setup
from tests.integration.knowledge.test_actual_revisions import edit, ingested, submit
from tests.integration.knowledge.test_canonical_catalog import config, run


class ScopedVectors(Vectors):
    def __init__(self):
        super().__init__()
        self.scopes = {}
        self.deletions = []
        self.fail_delete = False

    async def upsert_representations(self, manifest, embeddings, *, generation_id):
        self.scopes.setdefault(generation_id, {}).update(
            {
                u.representation_id: (
                    u.content_reference.knowledge_base_id,
                    u.content_reference.document_id,
                )
                for u in manifest.units
            }
        )
        return await super().upsert_representations(
            manifest, embeddings, generation_id=generation_id
        )

    async def delete_document(self, base_id, document_id, *, generation_ids):
        await self._delete(base_id, generation_ids, document_id)

    async def delete_base(self, base_id, *, generation_ids):
        await self._delete(base_id, generation_ids, None)

    async def _delete(self, base_id, generation_ids, document_id):
        if self.fail_delete:
            self.fail_delete = False
            raise RuntimeError("private external failure")
        self.deletions.append((base_id, document_id, generation_ids))
        for generation_id in generation_ids:
            for key, (base, document) in tuple(self.scopes.get(generation_id, {}).items()):
                if base == base_id and (document_id is None or document == document_id):
                    self.points[generation_id].pop(key, None)
                    del self.scopes[generation_id][key]


async def deletion_setup(url, tmp_path, **budgets):
    parts = list(await setup(url, tmp_path))
    vectors = ScopedVectors()
    parts[7] = vectors
    runner = parts[9]
    runner.coordinator.indexing.store = vectors
    deletion = KnowledgeDeletionCoordinator(
        parts[1],
        parts[2],
        vectors,
        runner.coordinator,
        runner.publication,
        profile=runner.profile,
        **budgets,
    )
    parts[8] = replace(parts[8], deletion_coordinator=deletion)
    return tuple(parts), deletion, vectors


def test_document_deletion_journals_scope_and_finishes_all_stores(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts, deletion, vectors = await deletion_setup(postgres_url, tmp_path)
        engine, factory, store = parts[:3]
        try:
            a, ca, _ = await ingested(parts, tmp_path)
            b, cb, _ = await ingested(parts, tmp_path, 1)
            async with factory() as session:
                generation = (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id
            existing_collections = set(vectors.points)
            survivor_points = {
                generation_id: {
                    key: vectors.points[generation_id][key]
                    for key, scope in owners.items()
                    if scope[1] == b.document_id
                }
                for generation_id, owners in vectors.scopes.items()
            }
            result = await parts[8].delete_document(a.knowledge_base_id, a.document_id)
            assert set(vectors.points) == existing_collections
            assert all(
                vectors.points[generation_id][key] == point
                for generation_id, points in survivor_points.items()
                for key, point in points.items()
            )
            assert result.state == "deleted"
            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.high_water_mark == 1 and catalog.revision == 2
                assert catalog.current_generation_id == generation
                assert await current_canonical(session, a.document_id) is None
                assert (await current_canonical(session, b.document_id)).id == cb.id
                assert (await session.get(KnowledgeDocument, a.document_id)).revision == 2
                journal = await session.get(KnowledgeDeletionJob, result.id)
                assert journal.writes_blocked and journal.qdrant_deleted
                assert journal.artifacts_deleted and journal.metadata_finalized
                assert "catalogMutationId" not in journal.checkpoint_json
                assert generation in {
                    UUID(value) for value in journal.checkpoint_json["generationIds"]
                }
            assert not store.version_root(
                ArtifactIds(a.knowledge_base_id, a.document_id, ca.id)
            ).exists()
            assert all(
                a.knowledge_base_id != scope[0]
                for rows in vectors.scopes.values()
                for scope in rows.values()
            )
            assert any(
                b.knowledge_base_id == scope[0]
                for rows in vectors.scopes.values()
                for scope in rows.values()
            )
            assert (tmp_path / "source-0.pdf").exists()
            before = len(vectors.deletions)
            assert (await deletion.resume(result.id)).id == result.id
            assert len(vectors.deletions) == before
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("failure", ["vectors", "artifacts"])
def test_failed_document_deletion_resumes_same_journal_without_repeating_completed_steps(
    postgres_url, tmp_path, failure, monkeypatch
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts, deletion, vectors = await deletion_setup(postgres_url, tmp_path)
        engine, factory, store = parts[:3]
        try:
            job, _, _ = await ingested(parts, tmp_path)
            if failure == "vectors":
                vectors.fail_delete = True
            else:
                original = store.delete_version_tree

                def fail_once(ids):
                    monkeypatch.setattr(store, "delete_version_tree", original)
                    raise OSError("private filesystem error")

                monkeypatch.setattr(store, "delete_version_tree", fail_once)
            first = await deletion.request_document_delete(job.knowledge_base_id, job.document_id)
            assert first.state == "delete_failed" and first.error_category == "delete_incomplete"
            async with factory() as session:
                failed = await session.get(KnowledgeDeletionJob, first.id)
                assert (
                    failed.writes_blocked
                    and not failed.artifacts_deleted
                    and not failed.metadata_finalized
                )
                assert failed.qdrant_deleted == (failure == "artifacts")
                assert failed.checkpoint_json["claimsDrained"]
            assert (
                await deletion.request_document_delete(job.knowledge_base_id, job.document_id)
            ).state == "deleted"
            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.revision == 1 and catalog.high_water_mark == 1
                assert (await session.get(KnowledgeDocument, job.document_id)).revision == 2
                assert (await session.get(KnowledgeDeletionJob, first.id)).attempt == 2
            assert len(vectors.deletions) == 1
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("empty", [True, False])
def test_knowledge_base_deletion_without_current_head_cleans_reserved_source_without_fake_mutation(
    postgres_url, tmp_path, empty
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts, deletion, vectors = await deletion_setup(postgres_url, tmp_path)
        engine, factory, store = parts[:3]
        try:
            if empty:
                base = uuid4()
                async with factory.begin() as session:
                    session.add(KnowledgeBase(id=base, name="empty"))
            else:
                job_id = await accept(factory, parts[8], tmp_path)
                async with factory() as session:
                    job = await session.get(KnowledgeIngestionJob, job_id)
                    base = job.knowledge_base_id
                    ids = ArtifactIds(base, job.document_id, job.candidate_canonical_id)
                assert store.version_root(ids).exists()
            result = await deletion.request_knowledge_base_delete(base)
            assert result.state == "deleted"
            async with factory() as session:
                assert (await session.get(KnowledgeBase, base)).state == "deleted"
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id is None
                assert not (await session.scalars(select(KnowledgeMutation))).all()
                assert not (await session.scalars(select(CanonicalRevision))).all()
                receipt = await session.get(KnowledgeDeletionJob, result.id)
                assert (
                    receipt.checkpoint_json["pruneNotRequired"]
                    and receipt.checkpoint_json["generationIds"] == []
                )
                if not empty:
                    row = await session.get(KnowledgeIngestionJob, job_id)
                    assert row.stage == "terminal_failed" and row.cancel_requested_at
                    assert not store.version_root(ids).exists()
            assert vectors.deletions == [(base, None, ())]
        finally:
            await engine.dispose()

    run(exercise())


def test_cleanup_includes_original_pending_command_all_candidates_image_intake_and_staging(
    postgres_url, tmp_path
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from PIL import Image

        from src.modules.knowledge.ingestion.checkpoints import (
            load_operation_checkpoint,
            write_operation_checkpoint,
        )
        from src.modules.knowledge.schemas import KnowledgeImageIntakeRequest

        parts, deletion, _ = await deletion_setup(postgres_url, tmp_path)
        engine, factory, store = parts[:3]
        try:
            job, _, manifest = await ingested(parts, tmp_path)
            operation_id = await submit(
                parts, job, edit(manifest.blocks[0].block_id, "pending edit")
            )
            image = tmp_path / "selected.png"
            Image.new("RGB", (8, 8), "red").save(image)
            image_view = await parts[8].accept_chunk_image(
                job.knowledge_base_id,
                job.document_id,
                KnowledgeImageIntakeRequest(idempotency_key=uuid4(), selected_path=str(image)),
            )
            roots = [uuid4(), uuid4()]
            async with factory.begin() as session:
                loaded = await load_operation_checkpoint(session, operation_id)
                operation = loaded.operation
                roots.insert(0, operation.candidate_canonical_id)
                operation.candidate_canonical_id = roots[-1]
                operation.command_json = {**operation.command_json, "ready": False}
                write_operation_checkpoint(
                    operation,
                    loaded.checkpoint.model_copy(
                        update={
                            "candidate_canonical_id": roots[-1],
                            "candidate_history": tuple(roots[:-1]),
                        }
                    ),
                )
            for root_id in roots:
                store.write_immutable(
                    ArtifactIds(job.knowledge_base_id, job.document_id, root_id),
                    PurePosixPath("derived/owned.bin"),
                    BytesIO(b"owned candidate"),
                )
            store.stage_source(operation_id, BytesIO(b"orphan staged input"), ".pdf")
            result = await deletion.request_document_delete(job.knowledge_base_id, job.document_id)
            assert result.state == "deleted"
            for root_id in (*roots, image_view.intake_id):
                assert not store.version_root(
                    ArtifactIds(job.knowledge_base_id, job.document_id, root_id)
                ).exists()
            assert not (store.root / "staging" / str(operation_id)).exists()
            assert image.exists() and (tmp_path / "source-0.pdf").exists()
            async with factory() as session:
                assert (
                    await session.get(KnowledgeMutation, image_view.intake_id)
                ).state == "applied"
                assert (await session.get(KnowledgeMutation, operation_id)).state == "failed"
        finally:
            await engine.dispose()

    run(exercise())


class Crash(BaseException):
    pass


@pytest.mark.parametrize(
    "boundary",
    [
        "_enumerate",
        "_mark_checkpoint",
        "qdrant_deleted",
        "artifacts_deleted",
        "_finalize",
    ],
)
def test_durable_deletion_boundaries_resume_without_another_watermark_or_prune(
    postgres_url, tmp_path, boundary, monkeypatch
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts, deletion, _ = await deletion_setup(postgres_url, tmp_path)
        engine, factory = parts[:2]
        try:
            job, _, _ = await ingested(parts, tmp_path)
            method = "_mark" if boundary in {"qdrant_deleted", "artifacts_deleted"} else boundary
            original = getattr(deletion, method)

            async def crash(*args, **kwargs):
                result = await original(*args, **kwargs)
                if method != "_mark" or boundary in kwargs:
                    monkeypatch.setattr(deletion, method, original)
                    raise Crash()
                return result

            monkeypatch.setattr(deletion, method, crash)
            with pytest.raises(Crash):
                await deletion.request_document_delete(job.knowledge_base_id, job.document_id)
            async with factory() as session:
                receipt = await session.scalar(select(KnowledgeDeletionJob))
            assert (await deletion.resume(receipt.id)).state == "deleted"
            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.revision == 1 and catalog.high_water_mark == 1
                assert (await session.get(KnowledgeDocument, job.document_id)).revision == 2
        finally:
            await engine.dispose()

    run(exercise())


def test_completed_pre_retirement_audit_replays_without_decoding_old_roots(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts, deletion, vectors = await deletion_setup(postgres_url, tmp_path)
        engine, factory = parts[:2]
        try:
            base = uuid4()
            async with factory.begin() as session:
                session.add(KnowledgeBase(id=base, name="old audit", state="deleted"))
                await session.flush()
                journal = KnowledgeDeletionJob(
                    id=uuid4(),
                    knowledge_base_id=base,
                    target_kind="knowledge_base",
                    state="deleted",
                    attempt=1,
                    writes_blocked=True,
                    qdrant_deleted=True,
                    artifacts_deleted=True,
                    metadata_finalized=True,
                    target_version_ids_json=[str(uuid4())],
                    artifact_roots_json=["retired absent root"],
                    checkpoint_json={"schemaVersion": 1},
                )
                session.add(journal)
            assert (await deletion.request_knowledge_base_delete(base)).id == journal.id
            assert not vectors.deletions
        finally:
            await engine.dispose()

    run(exercise())


def test_concurrent_delete_requests_replay_one_journal_and_receipt(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts, deletion, _ = await deletion_setup(postgres_url, tmp_path)
        engine, factory = parts[:2]
        try:
            job, _, _ = await ingested(parts, tmp_path)
            results = await asyncio.gather(
                *(
                    deletion.request_document_delete(job.knowledge_base_id, job.document_id)
                    for _ in range(4)
                )
            )
            assert {x.id for x in results} == {results[0].id}
            assert all(x.state == "deleted" for x in results)
            async with factory() as session:
                assert len((await session.scalars(select(KnowledgeDeletionJob))).all()) == 1
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.high_water_mark == 1 and catalog.revision == 1
        finally:
            await engine.dispose()

    run(exercise())


def test_public_delete_route_replays_safe_deleted_journal(postgres_url, tmp_path):
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine, text

    from src.infrastructure.app_factory import create_app
    from src.modules.knowledge.composition import KnowledgeIntegrations
    from tests.integration.knowledge.test_knowledge_catalog_api import _settings

    command.upgrade(config(postgres_url), "head")
    base_id = uuid4()
    engine = create_engine(postgres_url)
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO knowledge_bases (id,name,state) VALUES (:id,'Base','active')"),
            {"id": base_id},
        )
    engine.dispose()
    vectors = ScopedVectors()
    app = create_app(
        _settings(postgres_url, tmp_path),
        knowledge_integrations=KnowledgeIntegrations(object(), object(), vectors),
    )
    with TestClient(app) as client:
        path = f"/api/v1/knowledge-bases/{base_id}"
        assert client.delete(path).status_code == 401
        first = client.delete(
            path, headers={"authorization": "Bearer public-token-for-integration-tests"}
        )
        replay = client.delete(
            path, headers={"authorization": "Bearer public-token-for-integration-tests"}
        )
    assert first.status_code == 200 and replay.json() == first.json()
    assert set(first.json()) == {
        "id",
        "knowledgeBaseId",
        "documentId",
        "state",
        "errorCategory",
        "createdAt",
        "updatedAt",
    }


def test_published_base_delete_preserves_other_base_and_refuses_retained_rollback(
    postgres_url, tmp_path
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from pypdf import PdfWriter

        from src.modules.knowledge.artifacts.manifest import GenerationManifest
        from src.modules.knowledge.generation import GenerationConflict
        from src.modules.knowledge.publication import CatalogConflict, GenerationNotReady
        from src.modules.knowledge.schemas import LocalFileIngestionRequest, LocalFileSelection
        from tests.integration.knowledge.test_generation_coordinator import rollback_operation

        parts, deletion, vectors = await deletion_setup(postgres_url, tmp_path)
        engine, factory, store = parts[:3]
        try:
            a, ca, _ = await ingested(parts, tmp_path)
            b, cb, _ = await ingested(parts, tmp_path, 1)
            data = BytesIO()
            pdf = PdfWriter()
            pdf.add_blank_page(width=60, height=70)
            pdf.write(data)
            second_source = tmp_path / "second-in-base.pdf"
            second_source.write_bytes(data.getvalue())
            views = await parts[8].accept_local_files(
                a.knowledge_base_id,
                LocalFileIngestionRequest(
                    idempotency_key=uuid4(),
                    files=(LocalFileSelection(ordinal=0, selected_path=str(second_source)),),
                ),
            )
            await parts[10].run(views[0].id)
            async with factory() as session:
                second = await session.get(KnowledgeIngestionJob, views[0].id)
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                retained_row = await session.get(IndexGeneration, catalog.current_generation_id)
                retained = GenerationManifest.model_validate(retained_row.manifest_json)
                retained_json = retained_row.manifest_json
            result = await deletion.request_knowledge_base_delete(a.knowledge_base_id)
            assert result.state == "deleted"
            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                new_current = catalog.current_generation_id
                assert catalog.revision == 4 and catalog.high_water_mark == 1
                assert (await current_canonical(session, b.document_id)).id == cb.id
                assert await current_canonical(session, a.document_id) is None
                assert await current_canonical(session, second.document_id) is None
                assert (
                    await session.get(IndexGeneration, retained.generation_id)
                ).manifest_json == retained_json
                assert (
                    await session.get(CanonicalRevision, ca.id)
                ).source_revision_id == a.source_revision_id
                assert (await session.get(KnowledgeBase, b.knowledge_base_id)).state == "active"
            rollback = await rollback_operation(factory, b, retained, 4)
            with pytest.raises((CatalogConflict, GenerationNotReady, GenerationConflict)):
                await parts[9].publication.rollback_generation(
                    retained, expected_catalog_revision=4, operation_id=rollback.id
                )
            async with factory() as session:
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id == new_current
            assert store.version_root(
                ArtifactIds(b.knowledge_base_id, b.document_id, cb.id)
            ).exists()
            assert (tmp_path / "source-0.pdf").exists() and second_source.exists()
            assert vectors.deletions[0][0:2] == (a.knowledge_base_id, None)
        finally:
            await engine.dispose()

    run(exercise())


def test_startup_recovers_deletion_before_generic_mutation_queue(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from src.modules.knowledge.ingestion.worker import KnowledgeWorker
        from tests.integration.knowledge.test_actual_revisions import publisher

        parts, deletion, _ = await deletion_setup(postgres_url, tmp_path)
        engine, factory = parts[:2]
        worker = KnowledgeWorker(
            parts[10],
            session_factory=factory,
            revision_publisher=publisher(parts),
            deletion_runner=deletion.resume,
        )
        try:
            a, _, _ = await ingested(parts, tmp_path)
            journal = await deletion._admit(a.knowledge_base_id, a.document_id, None)
            assert await worker._load_recovery_page("mutation", None, 128) == ()
            await worker.start()
            assert await worker.recover_nonterminal() == 0
            await worker.wait_idle()
            async with factory() as session:
                assert (await session.get(KnowledgeDeletionJob, journal)).state == "deleted"
        finally:
            await worker.stop()
            await engine.dispose()

    run(exercise())


def test_expected_revision_conflict_has_no_gate_or_watermark_effect(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from src.modules.knowledge.exceptions import KnowledgeRevisionConflict

        parts, deletion, vectors = await deletion_setup(postgres_url, tmp_path)
        engine, factory = parts[:2]
        try:
            a, _, _ = await ingested(parts, tmp_path)
            with pytest.raises(KnowledgeRevisionConflict):
                await deletion.request_document_delete(
                    a.knowledge_base_id, a.document_id, expected_revision=999
                )
            async with factory() as session:
                assert (await session.get(KnowledgeDocument, a.document_id)).state == "active"
                assert (await session.get(KnowledgeGenerationCatalog, 1)).high_water_mark == 0
                assert not (await session.scalars(select(KnowledgeDeletionJob))).all()
            assert not vectors.deletions
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("boundary", ["publication_transaction", "finalization_transaction"])
def test_actual_owner_transactions_rollback_prune_or_finalization_atomically(
    postgres_url, tmp_path, monkeypatch, boundary
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from sqlalchemy import event

        parts, deletion, vectors = await deletion_setup(postgres_url, tmp_path)
        engine, factory = parts[:2]
        observer = None
        try:
            job, _, _ = await ingested(parts, tmp_path)
            if boundary == "publication_transaction":
                original = deletion.publication.publish_generation_in_transaction

                async def fail_publication(*args, **kwargs):
                    await original(*args, **kwargs)
                    monkeypatch.setattr(
                        deletion.publication, "publish_generation_in_transaction", original
                    )
                    raise Crash()

                monkeypatch.setattr(
                    deletion.publication, "publish_generation_in_transaction", fail_publication
                )
            else:

                def fail_finalization(_connection, _cursor, statement, parameters, _context, _many):
                    values = parameters.values() if isinstance(parameters, dict) else parameters
                    if (
                        statement.startswith("UPDATE knowledge_deletion_jobs")
                        and "deleted" in values
                    ):
                        raise Crash()

                observer = fail_finalization
                event.listen(engine.sync_engine, "before_cursor_execute", observer)
            with pytest.raises(Crash):
                if boundary == "publication_transaction":
                    await deletion.request_knowledge_base_delete(job.knowledge_base_id)
                else:
                    await deletion.request_document_delete(job.knowledge_base_id, job.document_id)
            if observer is not None:
                event.remove(engine.sync_engine, "before_cursor_execute", observer)
                observer = None
            async with factory() as session:
                journal = await session.scalar(select(KnowledgeDeletionJob))
                assert journal.state == "deleting" and not journal.metadata_finalized
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                if boundary == "publication_transaction":
                    assert (
                        catalog.revision == 1
                        and await current_canonical(session, job.document_id) is None
                    )
                    removal = await session.get(
                        KnowledgeMutation, UUID(journal.checkpoint_json["catalogMutationId"])
                    )
                    assert removal.state == "queued"
                    assert not removal.result_json["checkpoint"].get("publication_receipt")
                    assert (
                        not journal.checkpoint_json.get("pruneComplete") and not vectors.deletions
                    )
                else:
                    assert (
                        catalog.revision == 1
                        and journal.qdrant_deleted
                        and journal.artifacts_deleted
                    )
                    assert (
                        await session.get(KnowledgeDocument, job.document_id)
                    ).state == "deleting"
            assert (await deletion.resume(journal.id)).state == "deleted"
            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.revision == (2 if boundary == "publication_transaction" else 1)
                assert catalog.high_water_mark == 1
        finally:
            if observer is not None:
                event.remove(engine.sync_engine, "before_cursor_execute", observer)
            await engine.dispose()

    run(exercise())


def test_overlapping_document_and_base_cleanup_replay_both_journals(
    postgres_url, tmp_path, monkeypatch
):
    import shutil
    import threading
    from pathlib import Path

    from src.modules.knowledge.artifacts.store import _filesystem_path

    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts, deletion, vectors = await deletion_setup(postgres_url, tmp_path)
        engine, factory, store = parts[:3]
        barrier, entered, removed = threading.Barrier(2), threading.Event(), threading.Event()
        order_lock = threading.Lock()
        calls = 0
        tasks = []
        try:
            a, ca, _ = await ingested(parts, tmp_path)
            b, cb, _ = await ingested(parts, tmp_path, 1)
            original_source = (tmp_path / "source-0.pdf").read_bytes()
            shared = _filesystem_path(
                store.version_root(ArtifactIds(a.knowledge_base_id, a.document_id, ca.id))
            )
            real_rmtree = shutil.rmtree

            def overlapping(path, *args, **kwargs):
                nonlocal calls
                if Path(path) == shared:
                    with order_lock:
                        calls += 1
                        winner = calls == 1
                    entered.set()
                    barrier.wait(timeout=10)  # both guarded existence checks saw this exact root
                    if winner:
                        try:
                            return real_rmtree(path, *args, **kwargs)
                        finally:
                            removed.set()
                    assert removed.wait(timeout=10)
                return real_rmtree(path, *args, **kwargs)

            monkeypatch.setattr(shutil, "rmtree", overlapping)
            tasks.append(
                asyncio.create_task(
                    deletion.request_document_delete(a.knowledge_base_id, a.document_id)
                )
            )
            assert await asyncio.to_thread(entered.wait, 10)
            tasks.append(
                asyncio.create_task(deletion.request_knowledge_base_delete(a.knowledge_base_id))
            )
            document, base = await asyncio.gather(*tasks)
            assert calls == 2
            assert document.id != base.id and document.state == base.state == "deleted"
            async with factory() as session:
                assert (await session.get(KnowledgeDocument, a.document_id)).state == "deleted"
                assert (await session.get(KnowledgeBase, a.knowledge_base_id)).state == "deleted"
                assert (await current_canonical(session, b.document_id)).id == cb.id
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.high_water_mark == 2
            before = len(vectors.deletions)
            assert (
                await deletion.request_document_delete(a.knowledge_base_id, a.document_id)
            ).id == document.id
            assert (await deletion.request_knowledge_base_delete(a.knowledge_base_id)).id == base.id
            assert len(vectors.deletions) == before
            assert not store.version_root(
                ArtifactIds(a.knowledge_base_id, a.document_id, ca.id)
            ).exists()
            assert store.version_root(
                ArtifactIds(b.knowledge_base_id, b.document_id, cb.id)
            ).exists()
            assert (tmp_path / "source-0.pdf").read_bytes() == original_source
            assert all(
                scope[0] != a.knowledge_base_id
                for rows in vectors.scopes.values()
                for scope in rows.values()
            )
            assert any(
                scope[0] == b.knowledge_base_id
                for rows in vectors.scopes.values()
                for scope in rows.values()
            )
        finally:
            barrier.abort()
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)
            await engine.dispose()

    run(exercise())


def test_batch_admission_revokes_all_targets_before_cleanup_and_retries_failed_item(
    postgres_url,
    tmp_path,
):
    from src.modules.knowledge.exceptions import KnowledgeDocumentNotFound
    from src.modules.knowledge.schemas import KnowledgeDocumentBatchCommand, KnowledgeDocumentTarget
    from tests.integration.knowledge.test_generation_coordinator import candidate, publish, ready

    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts, deletion, vectors = await deletion_setup(postgres_url, tmp_path)
        engine, factory, store = parts[:3]
        scheduled = []

        class Queue:
            async def enqueue_deletion(self, job_id):
                scheduled.append(job_id)

        service = replace(parts[8], worker=Queue())
        try:
            base_id = uuid4()
            documents = []
            for ordinal in range(2):
                job, canonical = await candidate(
                    factory, store, base=base_id, text=f"text {ordinal}"
                )
                generation = await ready(parts[9].coordinator, job, canonical)
                await publish(factory, store, job, generation)
                documents.append(canonical.document_id)
            failed_id = uuid4()
            async with factory.begin() as session:
                session.add(
                    KnowledgeDocument(
                        id=failed_id,
                        knowledge_base_id=base_id,
                        source_kind="local_file",
                        source_identity_sha256="b" * 64,
                        display_name="failed.pdf",
                        state="failed",
                    )
                )
            documents.append(failed_id)
            command_body = KnowledgeDocumentBatchCommand(
                action="delete",
                targets=tuple(
                    KnowledgeDocumentTarget(document_id=id, expected_revision=1) for id in documents
                ),
            )
            key = uuid4()
            upserts = vectors.upserts
            batch = await service.submit_document_batch(base_id, command_body, key)
            assert batch.state == "applied" and len(batch.items) == 3
            assert {item.target_id for item in batch.items} == set(documents)
            assert len(scheduled) == 3 and not vectors.deletions
            assert (await service.submit_document_batch(base_id, command_body, key)) == batch
            assert set(scheduled[:3]) == set(scheduled[3:])
            receipts = await service.list_document_deletions(base_id)
            assert {item.state for item in receipts} == {"deleting"}
            assert (await service.get_base(base_id)).documents == ()
            for identifier in documents:
                with pytest.raises(KnowledgeDocumentNotFound):
                    await service.get_document(base_id, identifier)
            async with factory() as session:
                target = await session.scalar(
                    select(KnowledgeDeletionJob).where(
                        KnowledgeDeletionJob.document_id == documents[0]
                    )
                )
            assert target is not None
            vectors.fail_delete = True
            assert (await deletion.resume(target.id)).state == "delete_failed"
            for job_id in set(scheduled) - {target.id}:
                assert (await deletion.resume(job_id)).state == "deleted"
            assert (await service.delete_document(base_id, documents[0])).state == "deleting"
            assert scheduled[-1] == target.id
            assert (await deletion.resume(target.id)).state == "deleted"
            assert {item.state for item in await service.list_document_deletions(base_id)} == {
                "deleted"
            }
            assert vectors.upserts == upserts
            assert (await service.get_base(base_id)).state == "active"
            replacement, canonical = await candidate(
                factory, store, base=base_id, text="replacement"
            )
            new = await ready(parts[9].coordinator, replacement, canonical)
            assert new.indexed_canonical_revision_ids == (canonical.id,)
            await publish(factory, store, replacement, new)
        finally:
            await engine.dispose()

    run(exercise())
