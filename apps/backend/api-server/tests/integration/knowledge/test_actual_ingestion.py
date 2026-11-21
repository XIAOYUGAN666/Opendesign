from __future__ import annotations

import asyncio
import zipfile
from dataclasses import replace
from datetime import UTC, datetime
from functools import partial
from io import BytesIO
from uuid import uuid4

import pytest
from alembic import command
from pypdf import PdfWriter
from pypdf.annotations import Text
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.modules.knowledge.artifacts.manifest import GenerationManifest
from src.modules.knowledge.artifacts.store import ArtifactStore
from src.modules.knowledge.composition import EmbeddingBatch, ProviderObservation
from src.modules.knowledge.enums import IngestionStage, KnowledgeErrorCategory
from src.modules.knowledge.generation import GenerationCoordinator
from src.modules.knowledge.ingestion.checkpoints import load_operation_checkpoint
from src.modules.knowledge.ingestion.stages.embed import EmbeddingRecoveryCache, EmbeddingStage
from src.modules.knowledge.ingestion.stages.indexing import KnowledgeIndexingStage
from src.modules.knowledge.ingestion.stages.parse import MinerUParseStage
from src.modules.knowledge.ingestion.worker import KnowledgeWorker
from src.modules.knowledge.integrations.mineru import (
    MinerUArtifactSet,
    MinerUProviderError,
    MinerUState,
    MinerUStatus,
    MinerUSubmission,
)
from src.modules.knowledge.models import (
    CanonicalRevision,
    GenerationCanonicalRevision,
    IndexGeneration,
    KnowledgeBase,
    KnowledgeGenerationCatalog,
    KnowledgeIngestionJob,
)
from src.modules.knowledge.publication import PublicationService
from src.modules.knowledge.representation.builder import RepresentationBuilder
from src.modules.knowledge.representation.canonical import CanonicalReader, CanonicalWriter
from src.modules.knowledge.representation.types import IndexCoverage
from src.modules.knowledge.retrieval.profile import RepresentationProfile
from src.modules.knowledge.schemas import LocalFileIngestionRequest, LocalFileSelection
from src.modules.knowledge.service import KnowledgeService, resume_source_under_claim
from tests.integration.knowledge.test_canonical_catalog import config, run


async def sealed_generation(session, job_id):
    checkpoint = (await load_operation_checkpoint(session, job_id)).checkpoint
    reservation = checkpoint.generation_reservation
    row = await session.get(IndexGeneration, reservation.generation_id)
    assert row.manifest_sha256 == reservation.ready_manifest_sha256
    return GenerationManifest.model_validate(row.manifest_json)


class MinerU:
    def __init__(self):
        self.submits = 0
        self.downloads = 0

    async def submit_file(self, segment):
        self.submits += 1
        return MinerUSubmission(segment.data_id, "synthetic")

    async def poll(self, submission):
        return MinerUStatus(MinerUState.SUCCEEDED, 100)

    async def save_all(self, submission, destination, *, status=None):
        self.downloads += 1
        destination.mkdir(parents=True)
        archive = destination / "result.zip"
        with zipfile.ZipFile(archive, "w") as target:
            target.writestr("document.md", "# Timber\n\nComplete engineering statement")
            target.writestr(
                "document_content_list.json",
                '[{"type":"text","page_idx":0,"text":"Complete engineering statement"}]',
            )
        return MinerUArtifactSet(archive)


class Provider:
    def __init__(self):
        self.calls = 0

    async def embed_text(self, items, *, query, guard=None):
        self.calls += 1
        return EmbeddingBatch(
            {i.id: (0.1,) * 2048 for i in items}, {}, (ProviderObservation("text-embedding-v4", 1),)
        )

    async def embed_visual(self, items, *, query, guard=None):
        self.calls += 1
        return EmbeddingBatch(
            {i.id: (0.1,) * 2560 for i in items},
            {},
            (ProviderObservation("qwen3-vl-embedding", 1),),
        )


class Vectors:
    def __init__(self):
        self.upserts = 0
        self.points = {}

    async def ensure_generation(self, *, generation_id, profile):
        self.points.setdefault(generation_id, {})

    async def read_reusable_embeddings(self, manifest, *, generation_id):
        return None

    async def upsert_representations(self, manifest, embeddings, *, generation_id):
        self.upserts += 1
        self.points[generation_id].update({u.representation_id: u for u in manifest.units})
        return await self.verify_representations(manifest, embeddings, generation_id=generation_id)

    async def verify_representations(self, manifest, embeddings, *, generation_id):
        return IndexCoverage(
            generation_id=generation_id,
            canonical_revision_id=manifest.canonical_revision_id,
            expected_representation_ids=tuple(u.representation_id for u in manifest.units),
            indexed_representation_ids=tuple(
                u.representation_id
                for u in manifest.units
                if str(u.representation_id) in embeddings.vectors
            ),
            failures=embeddings.failures,
        )


async def setup(url, tmp_path, *, transformer=None, compiler=None):
    from src.modules.knowledge.ingestion.pipeline import (
        DefaultPipelineStageRunner,
        KnowledgePipeline,
    )

    engine = create_async_engine(url)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=100_000)
    reader, writer = CanonicalReader(factory, store), CanonicalWriter(factory, store)
    mineru, provider, vectors = MinerU(), Provider(), Vectors()
    cache = EmbeddingRecoveryCache(store)
    coordinator = GenerationCoordinator(
        factory,
        store,
        reader,
        RepresentationBuilder(reader, store, transformer, compiler),
        EmbeddingStage(provider, store, cache),
        KnowledgeIndexingStage(vectors),
    )
    service = KnowledgeService(factory, store)
    runner = DefaultPipelineStageRunner(
        factory,
        store,
        MinerUParseStage(factory, store, mineru, poll_interval_seconds=0),
        writer,
        reader,
        coordinator,
        PublicationService(factory, store),
        profile=RepresentationProfile(version="canonical-v1", chunking_version="chunk-v1"),
    )
    pipeline = KnowledgePipeline(
        factory,
        runner,
        resume_source_under_claim=partial(resume_source_under_claim, factory, store),
        cache=cache,
    )
    return (
        engine,
        factory,
        store,
        reader,
        writer,
        mineru,
        provider,
        vectors,
        service,
        runner,
        pipeline,
    )


async def accept(factory, service, tmp_path, ordinal=0, *, page_label=None, extra_page=None):
    base = uuid4()
    async with factory.begin() as session:
        session.add(KnowledgeBase(id=base, name="Synthetic"))
    data = BytesIO()
    pdf = PdfWriter()
    pdf.add_blank_page(width=30 + ordinal, height=40)
    if page_label is not None:
        pdf.set_page_label(0, 0, prefix=page_label)
    if extra_page is not None:
        pdf.add_blank_page(width=30, height=40)
        if extra_page == "annotated":
            pdf.add_annotation(1, Text(rect=(0, 0, 20, 20), text="Review note"))
    pdf.write(data)
    path = tmp_path / f"source-{ordinal}.pdf"
    path.write_bytes(data.getvalue())
    result = await service.accept_local_files(
        base,
        LocalFileIngestionRequest(
            idempotency_key=uuid4(), files=(LocalFileSelection(ordinal=0, selected_path=str(path)),)
        ),
    )
    assert result[0].stage == IngestionStage.SOURCE_PREPARED
    return result[0].id


@pytest.mark.parametrize(
    ("extra_page", "expected"), [("blank", "complete"), ("annotated", "partial")]
)
def test_document_coverage_rechecks_legacy_pdf_page_gap(
    postgres_url, tmp_path, monkeypatch, extra_page, expected
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        engine, factory, store, *_, service, _runner, pipeline = await setup(postgres_url, tmp_path)
        try:
            job_id = await accept(factory, service, tmp_path, extra_page=extra_page)
            # Publish the exact historical gap with real artifact and generation verification.
            with monkeypatch.context() as legacy:
                legacy.setattr(
                    "src.modules.knowledge.representation.builder.unverified_pdf_page_gaps",
                    lambda _data, pages: pages,
                )
                await pipeline.run(job_id)
            async with factory() as session:
                job = await session.get(KnowledgeIngestionJob, job_id)
                assert job.stage == IngestionStage.PUBLISHED
                original = await sealed_generation(session, job_id)
                assert original.coverage_gaps == (
                    f"{job.candidate_canonical_id}:source_page_missing:2",
                )

            open_verified = store.open_verified
            source_reads = 0

            def count_source_reads(reference):
                nonlocal source_reads
                if reference.relative_path.parts[0] == "source":
                    source_reads += 1
                return open_verified(reference)

            monkeypatch.setattr(store, "open_verified", count_source_reads)
            listing = await service.list_documents(job.knowledge_base_id)
            repeated = await service.list_documents(job.knowledge_base_id)
            assert listing[0].index_coverage == repeated[0].index_coverage == expected
            assert source_reads == 1
            detail = await service.get_document(job.knowledge_base_id, job.document_id)
            assert detail.index_coverage == expected

            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.current_generation_id == original.generation_id
                persisted = await sealed_generation(session, job_id)
                assert persisted == original
        finally:
            await engine.dispose()

    run(exercise())


def test_claim_collision_keeps_same_generation_intake_notification(postgres_url, tmp_path):
    from src.modules.knowledge import crud

    command.upgrade(config(postgres_url), "head")

    async def exercise():
        engine, factory, *_, service, _runner, pipeline = await setup(postgres_url, tmp_path)
        busy, release_cleanup = asyncio.Event(), asyncio.Event()
        calls = 0
        original_run = pipeline.run

        async def run_with_claim_cleanup(job_id):
            nonlocal calls
            calls += 1
            await original_run(job_id)
            if calls == 1:
                busy.set()
                await release_cleanup.wait()

        pipeline.run = run_with_claim_cleanup
        worker = KnowledgeWorker(pipeline, session_factory=factory, concurrency=1)
        try:
            identifier = await accept(factory, service, tmp_path)
            await worker.start()
            async with crud.operation_claim(factory, identifier) as claimed:
                assert claimed
                await worker.enqueue(identifier)
                await asyncio.wait_for(busy.wait(), 5)
            await worker.enqueue(identifier)
            release_cleanup.set()
            await asyncio.wait_for(worker.wait_idle(), 20)
            async with factory() as session:
                row = await session.get(KnowledgeIngestionJob, identifier)
                assert row.stage == IngestionStage.PUBLISHED
            assert calls == 2
        finally:
            release_cleanup.set()
            await worker.stop()
            await engine.dispose()

    run(exercise())


def test_actual_ingest_publishes_complete_canonical_and_preserves_other_base(
    postgres_url, tmp_path, monkeypatch
):
    async def exercise():
        (
            engine,
            factory,
            store,
            reader,
            _writer,
            mineru,
            _provider,
            vectors,
            service,
            runner,
            pipeline,
        ) = await setup(postgres_url, tmp_path)
        try:
            index = runner.coordinator.index
            index_calls = []

            async def count_index(*, operation_id, manifest):
                index_calls.append(operation_id)
                return await index(operation_id=operation_id, manifest=manifest)

            monkeypatch.setattr(runner.coordinator, "index", count_index)
            jobs = []
            for ordinal in range(2):
                job_id = await accept(factory, service, tmp_path, ordinal)
                await pipeline.run(job_id)
                jobs.append(job_id)
            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.revision == 2
                ids = (
                    await session.scalars(
                        select(GenerationCanonicalRevision.canonical_revision_id).where(
                            GenerationCanonicalRevision.generation_id
                            == catalog.current_generation_id
                        )
                    )
                ).all()
                assert len(ids) == 2
                for job_id in jobs:
                    job = await session.get(KnowledgeIngestionJob, job_id)
                    assert job.stage == IngestionStage.PUBLISHED
                    assert job.started_at is not None
                    loaded = await load_operation_checkpoint(session, job_id)
                    assert loaded.checkpoint.publication_receipt is not None
                    canonical = await session.get(CanonicalRevision, job.candidate_canonical_id)
                    manifest = await reader.load_manifest(canonical)
                    assert any(
                        a.relative_path == "manifests/canonical.json"
                        and a.sha256 == manifest.sha256
                        for a in loaded.checkpoint.artifacts
                    )
                    assert manifest.inventory.status == "verified"
                    assert (
                        manifest.blocks
                        and reader.read_body(manifest.blocks[0]).block.text
                        == "Complete engineering statement"
                    )
                    assert any(
                        a.relative_path.endswith("raw-result.zip") for a in manifest.artifacts
                    )
                before = catalog.current_generation_id
            await pipeline.run(jobs[0])
            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.revision == 2 and catalog.current_generation_id == before
            assert mineru.submits == 2
            assert vectors.upserts == 2
            assert index_calls == jobs
            async with factory() as session:
                first, second = [await load_operation_checkpoint(session, id) for id in jobs]
                reservation = second.checkpoint.generation_reservation
                assert reservation.inherited_canonical_ids == {
                    first.operation.candidate_canonical_id
                }
                assert {p.canonical_revision_id for p in reservation.partitions} == {
                    second.operation.candidate_canonical_id
                }
            assert not list(store.root.glob("staging/*/embedding-batches/*.json"))
        finally:
            await engine.dispose()

    run(exercise())


@pytest.fixture(autouse=True)
def migrate_disposable_database(postgres_url):
    command.upgrade(config(postgres_url), "head")


def test_unexpected_ingestion_failure_exposes_retry_from_saved_stage(
    postgres_url, tmp_path, monkeypatch
):
    async def exercise():
        engine, factory, _, _, _, _, _, _, service, runner, pipeline = await setup(
            postgres_url, tmp_path
        )
        try:
            job_id = await accept(factory, service, tmp_path)

            async def fail(_job):
                raise RuntimeError("private synthetic worker error")

            with monkeypatch.context() as patch:
                patch.setattr(runner, "advance", fail)
                await pipeline.run(job_id)
            async with factory() as session:
                job = await session.get(KnowledgeIngestionJob, job_id)
                assert job.stage == IngestionStage.RETRYABLE_FAILED
                assert job.safe_error_category == KnowledgeErrorCategory.INGESTION_INTERRUPTED
                assert job.checkpoint_json["resumeStage"] == IngestionStage.SOURCE_PREPARED
                assert "private synthetic worker error" not in str(job.checkpoint_json)
            await service.retry_ingestion(job_id, uuid4())
            await pipeline.run(job_id)
            async with factory() as session:
                job = await session.get(KnowledgeIngestionJob, job_id)
                assert job.stage == IngestionStage.PUBLISHED
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize(
    "boundary",
    [
        "artifacts_saved",
        "normalized",
        "chunked",
        "cache_write",
        "qdrant_staged",
        "coverage_verified",
        "published",
        "materialize",
        "persist",
        "upsert",
        "publish_transaction",
    ],
)
def test_crash_resume_keeps_saved_parse_and_exactly_one_publication(
    postgres_url, tmp_path, monkeypatch, boundary
):
    async def exercise():
        (
            engine,
            factory,
            store,
            reader,
            writer,
            mineru,
            provider,
            vectors,
            service,
            stage_runner,
            pipeline,
        ) = await setup(postgres_url, tmp_path)
        try:
            job_id = await accept(factory, service, tmp_path)
            with monkeypatch.context() as patch:
                if boundary == "materialize":
                    original = writer.materialize

                    def crash(*args, **kwargs):
                        original(*args, **kwargs)
                        raise asyncio.CancelledError

                    patch.setattr(writer, "materialize", crash)
                elif boundary == "persist":
                    original = writer.persist

                    async def crash(*args, **kwargs):
                        await original(*args, **kwargs)
                        raise asyncio.CancelledError

                    patch.setattr(writer, "persist", crash)
                elif boundary == "cache_write":
                    original = pipeline.cache.write

                    def crash(*args, **kwargs):
                        original(*args, **kwargs)
                        raise asyncio.CancelledError

                    patch.setattr(pipeline.cache, "write", crash)
                elif boundary in {"upsert", "publish_transaction"}:
                    owner = vectors if boundary == "upsert" else stage_runner.publication
                    name = (
                        "upsert_representations"
                        if boundary == "upsert"
                        else "publish_generation_in_transaction"
                    )
                    original = getattr(owner, name)

                    async def crash(*args, **kwargs):
                        await original(*args, **kwargs)
                        raise asyncio.CancelledError

                    patch.setattr(owner, name, crash)
                else:
                    original = stage_runner.advance

                    async def crash(job):
                        await original(job)
                        async with factory() as session:
                            row = await session.get(KnowledgeIngestionJob, job_id)
                            if row.stage == boundary:
                                raise asyncio.CancelledError

                    patch.setattr(stage_runner, "advance", crash)
                with pytest.raises(asyncio.CancelledError):
                    await pipeline.run(job_id)
            async with factory() as session:
                job = await session.get(KnowledgeIngestionJob, job_id)
                canonical_id = job.candidate_canonical_id
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                if boundary in {"materialize", "persist"}:
                    assert await session.get(CanonicalRevision, canonical_id) is None
                    assert job.stage == IngestionStage.ARTIFACTS_SAVED
                if boundary == "publish_transaction":
                    assert catalog.current_generation_id is None and catalog.revision == 0
                    assert (
                        await load_operation_checkpoint(session, job_id)
                    ).checkpoint.publication_receipt is None
            calls = provider.calls
            await asyncio.gather(pipeline.run(job_id), pipeline.run(job_id))
            async with factory() as session:
                job = await session.get(KnowledgeIngestionJob, job_id)
                assert (
                    job.stage == IngestionStage.PUBLISHED
                    and job.candidate_canonical_id == canonical_id
                )
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.revision == 1
                canonical = await session.get(CanonicalRevision, canonical_id)
                manifest = await reader.load_manifest(canonical)
                assert reader.read_body(manifest.blocks[0]).location.physical_page == 1
            assert mineru.submits == mineru.downloads == 1
            if boundary in {"upsert", "publish_transaction", "published", "coverage_verified"}:
                assert provider.calls == calls
            remaining = list(store.root.glob("staging/*/embedding-batches/*.json"))
            if boundary == "cache_write":
                assert len(remaining) == 1
                async with factory() as session:
                    checkpoint = (await load_operation_checkpoint(session, job_id)).checkpoint
                    attempts = checkpoint.generation_reservation.partitions[0].attempts
                    assert len(attempts) == 2 and attempts[0].cache_record is None
                    assert remaining[0].stem == attempts[0].batch_name
            else:
                assert not remaining
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("owned", ["complete", "missing", "corrupt"])
def test_worker_recovers_accepted_owned_source_under_existing_claim(
    postgres_url, tmp_path, monkeypatch, owned
):
    async def exercise():
        (
            engine,
            factory,
            store,
            _reader,
            _writer,
            mineru,
            provider,
            vectors,
            service,
            _stage_runner,
            pipeline,
        ) = await setup(postgres_url, tmp_path)
        base, job_id = uuid4(), uuid4()
        try:
            async with factory.begin() as session:
                session.add(KnowledgeBase(id=base, name="Recovered"))
            output = BytesIO()
            pdf = PdfWriter()
            pdf.add_blank_page(width=30, height=40)
            pdf.write(output)
            staged = replace(
                store.stage_source(job_id, BytesIO(output.getvalue()), ".pdf"),
                display_name="owned.pdf",
                source_identity_sha256="c" * 64,
                source_mime_type="application/pdf",
            )
            commit = ArtifactStore.commit_source

            def crash(self, ids, value):
                if owned != "missing":
                    record = commit(self, ids, value)
                    if owned == "corrupt":
                        from src.modules.knowledge.artifacts.store import _filesystem_path

                        target = _filesystem_path(
                            self.version_root(ids) / str(record.relative_path)
                        )
                        target.chmod(0o600)
                        target.write_bytes(b"corrupt")
                raise asyncio.CancelledError

            with monkeypatch.context() as patch:
                patch.setattr(ArtifactStore, "commit_source", crash)
                with pytest.raises(asyncio.CancelledError):
                    await service._commit_staged_local_file(base, job_id, uuid4(), staged, store)
            async with factory() as session:
                assert (await session.get(KnowledgeIngestionJob, job_id)).stage == "accepted"
            # Pipeline owns the same session-level claim. A second acquiring
            # connection here would fail/deadlock instead of recovering source.
            worker = KnowledgeWorker(pipeline, session_factory=factory, concurrency=1)
            await worker.start()
            try:
                assert await worker.recover_nonterminal() == 0
                await asyncio.wait_for(worker.wait_idle(), timeout=30)
            finally:
                await worker.stop()
            async with factory() as session:
                job = await session.get(KnowledgeIngestionJob, job_id)
                assert job.stage == ("published" if owned == "complete" else "terminal_failed")
                if owned != "complete":
                    assert job.safe_error_category == "artifact_integrity_failed"
                    assert mineru.submits == provider.calls == vectors.upserts == 0
                else:
                    assert job.source_revision_id is not None
                    assert job.checkpoint_json["intake"]["sha256"] == staged.sha256
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("interruption", ["cancel", "attempt"])
def test_changed_attempt_or_cancel_blocks_actual_provider_effects(
    postgres_url, tmp_path, monkeypatch, interruption
):
    async def exercise():
        (
            engine,
            factory,
            _store,
            _reader,
            _writer,
            mineru,
            provider,
            vectors,
            service,
            stage_runner,
            pipeline,
        ) = await setup(postgres_url, tmp_path)
        try:
            job_id = await accept(factory, service, tmp_path)
            original = stage_runner.advance

            async def invalidate(job):
                if job.stage == IngestionStage.NORMALIZED:
                    async with factory.begin() as session:
                        row = await session.get(KnowledgeIngestionJob, job.id, with_for_update=True)
                        if interruption == "cancel":
                            row.cancel_requested_at = datetime.now(UTC)
                        else:
                            row.generation = uuid4()
                    await original(job)
                else:
                    await original(job)

            monkeypatch.setattr(stage_runner, "advance", invalidate)
            await pipeline.run(job_id)
            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.current_generation_id is None and catalog.revision == 0
                assert (
                    await session.get(KnowledgeIngestionJob, job_id)
                ).stage == IngestionStage.NORMALIZED
            assert mineru.submits == 1 and provider.calls == vectors.upserts == 0
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize(
    "checkpoint",
    [{"schema_version": 1}, {"pipelineStages": {"source_prepared": {"schema_version": 1}}}],
)
def test_retired_checkpoint_cannot_submit_new_parse(postgres_url, tmp_path, checkpoint):
    async def exercise():
        (
            engine,
            factory,
            _store,
            _reader,
            _writer,
            mineru,
            provider,
            vectors,
            service,
            _stage_runner,
            pipeline,
        ) = await setup(postgres_url, tmp_path)
        try:
            job_id = await accept(factory, service, tmp_path)
            async with factory.begin() as session:
                row = await session.get(KnowledgeIngestionJob, job_id)
                row.checkpoint_json = {**row.checkpoint_json, **checkpoint}
            await pipeline.run(job_id)
            async with factory() as session:
                row = await session.get(KnowledgeIngestionJob, job_id)
                assert row.stage == IngestionStage.TERMINAL_FAILED
                assert row.safe_error_category == "artifact_integrity_failed"
            assert mineru.submits == provider.calls == vectors.upserts == 0
        finally:
            await engine.dispose()

    run(exercise())


def test_retry_restores_v2_checkpoint_and_retains_cache_ownership(
    postgres_url, tmp_path, monkeypatch
):
    async def exercise():
        from src.modules.knowledge.enums import KnowledgeErrorCategory
        from src.modules.knowledge.integrations.qdrant import QdrantIntegrationError

        (
            engine,
            factory,
            _store,
            _reader,
            _writer,
            mineru,
            provider,
            vectors,
            service,
            _stage_runner,
            pipeline,
        ) = await setup(postgres_url, tmp_path)
        try:
            job_id = await accept(factory, service, tmp_path)

            async def unavailable(*args, **kwargs):
                raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_UNAVAILABLE)

            with monkeypatch.context() as patch:
                patch.setattr(vectors, "upsert_representations", unavailable)
                await pipeline.run(job_id)
            async with factory() as session:
                row = await session.get(KnowledgeIngestionJob, job_id)
                assert row.stage == IngestionStage.RETRYABLE_FAILED
                assert row.safe_error_category == KnowledgeErrorCategory.QDRANT_UNAVAILABLE
                before = row.generation
            calls = provider.calls
            receipt = await service.retry_ingestion(job_id, uuid4())
            async with factory() as session:
                loaded = await load_operation_checkpoint(session, job_id)
                assert loaded.checkpoint.stage == receipt.stage == IngestionStage.CHUNKED
                assert loaded.attempt_token != before
            await pipeline.run(job_id)
            async with factory() as session:
                assert (
                    await session.get(KnowledgeIngestionJob, job_id)
                ).stage == IngestionStage.PUBLISHED
            # A new attempt requires a new reservation/cache identity. The old
            # cache remains owned until committed terminal cleanup.
            assert provider.calls >= calls and mineru.submits == 1
        finally:
            await engine.dispose()

    run(exercise())


def test_explicit_retry_revalidates_existing_mineru_archive(postgres_url, tmp_path, monkeypatch):
    async def exercise():
        engine, factory, _, _, _, mineru, provider, _, service, _, pipeline = await setup(
            postgres_url, tmp_path
        )
        try:
            job_id = await accept(factory, service, tmp_path)

            async def invalid_archive(*args, **kwargs):
                raise MinerUProviderError(KnowledgeErrorCategory.MINERU_OUTPUT_INVALID)

            with monkeypatch.context() as patch:
                patch.setattr(mineru, "save_all", invalid_archive)
                await pipeline.run(job_id)
            async with factory() as session:
                row = await session.get(KnowledgeIngestionJob, job_id)
                assert row.stage == IngestionStage.TERMINAL_FAILED
                assert row.safe_error_category == KnowledgeErrorCategory.MINERU_OUTPUT_INVALID
            assert mineru.submits == 1 and provider.calls == 0
            receipt = await service.retry_ingestion(job_id, uuid4())
            assert receipt.stage == IngestionStage.MINERU_PROCESSING
            await pipeline.run(job_id)
            async with factory() as session:
                row = await session.get(KnowledgeIngestionJob, job_id)
                assert row.stage == IngestionStage.PUBLISHED and row.attempt == 2
            assert mineru.submits == mineru.downloads == 1
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("change", ["cancel", "hwm"])
def test_final_publication_rechecks_live_state_after_asset_verification(
    postgres_url, tmp_path, monkeypatch, change
):
    async def exercise():
        (
            engine,
            factory,
            _store,
            _reader,
            _writer,
            _mineru,
            _provider,
            _vectors,
            service,
            stage_runner,
            pipeline,
        ) = await setup(postgres_url, tmp_path)
        try:
            job_id = await accept(factory, service, tmp_path)
            verify = stage_runner.publication._verify_assets
            changed = False

            async def invalidate(manifest):
                nonlocal changed
                await verify(manifest)
                if not changed:
                    changed = True
                    async with factory.begin() as session:
                        if change == "cancel":
                            row = await session.get(KnowledgeIngestionJob, job_id)
                            row.cancel_requested_at = datetime.now(UTC)
                        else:
                            catalog = await session.get(
                                KnowledgeGenerationCatalog, 1, with_for_update=True
                            )
                            catalog.high_water_mark += 1

            monkeypatch.setattr(stage_runner.publication, "_verify_assets", invalidate)
            await pipeline.run(job_id)
            async with factory() as session:
                row = await session.get(KnowledgeIngestionJob, job_id)
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                checkpoint = (await load_operation_checkpoint(session, job_id)).checkpoint
                if change == "cancel":
                    assert (
                        row.stage != IngestionStage.PUBLISHED
                        and checkpoint.publication_receipt is None
                    )
                    assert catalog.current_generation_id is None and catalog.revision == 0
                else:
                    assert row.stage == IngestionStage.PUBLISHED
                    assert catalog.revision == 1 and catalog.high_water_mark == 1
                    assert checkpoint.generation_history
        finally:
            await engine.dispose()

    run(exercise())


def test_canonical_closure_retains_prepared_segmentation_and_source_metadata(
    postgres_url, tmp_path
):
    async def exercise():
        (
            engine,
            factory,
            _store,
            reader,
            _writer,
            _mineru,
            _provider,
            _vectors,
            service,
            _stage_runner,
            pipeline,
        ) = await setup(postgres_url, tmp_path)
        try:
            job_id = await accept(factory, service, tmp_path)
            await pipeline.run(job_id)
            async with factory() as session:
                job = await session.get(KnowledgeIngestionJob, job_id)
                canonical = await session.get(CanonicalRevision, job.candidate_canonical_id)
                manifest = await reader.load_manifest(canonical)
            paths = {a.relative_path for a in manifest.artifacts}
            assert "source/source.json" in paths
            assert "derived/source-segments.json" in paths
            assert any(p.startswith("derived/segments/") for p in paths)
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("kind", ["image", "office"])
def test_only_known_native_mapping_is_published(postgres_url, tmp_path, kind):
    async def exercise():
        from PIL import Image

        from src.modules.knowledge.schemas import KnowledgeChunkQuery

        (
            engine,
            factory,
            store,
            reader,
            _writer,
            mineru,
            provider,
            vectors,
            service,
            _stage_runner,
            pipeline,
        ) = await setup(postgres_url, tmp_path)
        try:
            base, job_id = uuid4(), uuid4()
            async with factory.begin() as session:
                session.add(KnowledgeBase(id=base, name="Native source"))
            output = BytesIO()
            if kind == "image":
                Image.new("RGB", (10, 10), "blue").save(output, format="PNG")
                suffix, mime = ".png", "image/png"
            else:
                from docx import Document

                document = Document()
                document.add_paragraph("Independent native paragraph")
                document.save(output)
                suffix, mime = (
                    ".docx",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            staged = replace(
                store.stage_source(job_id, BytesIO(output.getvalue()), suffix),
                display_name="synthetic" + suffix,
                source_identity_sha256="c" * 64,
                source_mime_type=mime,
            )
            result = await service._commit_staged_local_file(base, job_id, uuid4(), staged, store)
            assert result.stage == IngestionStage.SOURCE_PREPARED
            await pipeline.run(job_id)
            async with factory() as session:
                job = await session.get(KnowledgeIngestionJob, job_id)
                canonical = await session.get(CanonicalRevision, job.candidate_canonical_id)
                if kind == "image":
                    assert job.stage == IngestionStage.PUBLISHED
                    manifest = await reader.load_manifest(canonical)
                    assert manifest.inventory.objects[0].location.kind == "image"
                    assert all(b.location.kind == "image" for b in manifest.blocks)
                    sealed = await sealed_generation(session, job_id)
                    assert sealed.coverage == "partial"
                else:
                    assert job.stage == IngestionStage.PUBLISHED
                    manifest = await reader.load_manifest(canonical)
                    assert {block.location.kind for block in manifest.blocks} == {
                        "document",
                        "unknown",
                    }
                    assert manifest.inventory.status == "partial"
                    assert (
                        "provider_output_without_exact_native_location" in manifest.inventory.gaps
                    )
                    assert provider.calls and vectors.upserts
            assert mineru.submits == 1
            document = await service.get_document(base, result.document_id)
            assert document.index_coverage == "partial"
            chunks = await service.list_chunks(base, result.document_id, KnowledgeChunkQuery())
            assert {item.location.kind for item in chunks.items} == (
                {"image"} if kind == "image" else {"document", "unknown"}
            )
        finally:
            await engine.dispose()

    run(exercise())


def test_post_commit_cleanup_failure_retains_receipt_and_orphans(
    postgres_url, tmp_path, monkeypatch
):
    async def exercise():
        from src.modules.knowledge.artifacts.store import _filesystem_path

        (
            engine,
            factory,
            store,
            _reader,
            _writer,
            mineru,
            provider,
            vectors,
            service,
            _stage_runner,
            pipeline,
        ) = await setup(postgres_url, tmp_path)
        try:
            job_id = await accept(factory, service, tmp_path)
            upsert = vectors.upsert_representations
            preserved = _filesystem_path(
                store.root / "staging" / str(job_id) / "owned-parse-recovery.dat"
            )
            preserved.parent.mkdir(parents=True, exist_ok=True)
            preserved.write_bytes(b"retained owned recovery evidence")
            orphan = _filesystem_path(
                store.root / "staging" / str(job_id) / "embedding-batches" / "untrusted-orphan.json"
            )

            async def with_orphan(*args, **kwargs):
                orphan.parent.mkdir(parents=True, exist_ok=True)
                orphan.write_bytes(b"untrusted orphan")
                return await upsert(*args, **kwargs)

            def unavailable_cleanup(record):
                raise OSError("synthetic cleanup failure")

            with monkeypatch.context() as patch:
                patch.setattr(vectors, "upsert_representations", with_orphan)
                patch.setattr(pipeline.cache, "clear", unavailable_cleanup)
                await pipeline.run(job_id)
            calls, upserts = provider.calls, vectors.upserts
            async with factory() as session:
                row = await session.get(KnowledgeIngestionJob, job_id)
                assert row.stage == IngestionStage.PUBLISHED
                checkpoint = (await load_operation_checkpoint(session, job_id)).checkpoint
                revision = checkpoint.publication_receipt.catalog_revision
            await pipeline.run(job_id)
            async with factory() as session:
                assert (await session.get(KnowledgeGenerationCatalog, 1)).revision == revision == 1
            assert preserved.read_bytes() == b"retained owned recovery evidence"
            assert orphan.read_bytes() == b"untrusted orphan"
            assert len(list(orphan.parent.glob("*.json"))) == 1
            assert (provider.calls, vectors.upserts, mineru.submits) == (calls, upserts, 1)
        finally:
            await engine.dispose()

    run(exercise())


def test_cancel_during_parse_poll_stops_before_download_effect(postgres_url, tmp_path, monkeypatch):
    async def exercise():
        (
            engine,
            factory,
            _store,
            _reader,
            _writer,
            mineru,
            provider,
            vectors,
            service,
            _runner,
            pipeline,
        ) = await setup(postgres_url, tmp_path)
        try:
            job_id = await accept(factory, service, tmp_path)

            async def canceled_poll(submission):
                await service.cancel_ingestion(job_id, uuid4())
                return MinerUStatus(MinerUState.SUCCEEDED, 100)

            monkeypatch.setattr(mineru, "poll", canceled_poll)
            await pipeline.run(job_id)
            async with factory() as session:
                row = await session.get(KnowledgeIngestionJob, job_id)
                assert row.stage == IngestionStage.CANCELED
                assert (
                    await load_operation_checkpoint(session, job_id)
                ).checkpoint.stage == IngestionStage.CANCELED
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id is None
            assert (
                mineru.submits == 1 and mineru.downloads == provider.calls == vectors.upserts == 0
            )
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("terminal", [False, True])
def test_parser_failure_and_retry_keep_existing_submission_and_v2_stage(
    postgres_url, tmp_path, monkeypatch, terminal
):
    async def exercise():
        from src.modules.knowledge.enums import KnowledgeErrorCategory
        from src.modules.knowledge.integrations.mineru import MinerUProviderError

        (
            engine,
            factory,
            _store,
            _reader,
            _writer,
            mineru,
            _provider,
            _vectors,
            service,
            _runner,
            pipeline,
        ) = await setup(postgres_url, tmp_path)
        try:
            job_id = await accept(factory, service, tmp_path)

            async def unavailable(submission):
                category = (
                    KnowledgeErrorCategory.MINERU_PARSE_FAILED
                    if terminal
                    else KnowledgeErrorCategory.MINERU_UNAVAILABLE
                )
                raise MinerUProviderError(category)

            with monkeypatch.context() as patch:
                patch.setattr(mineru, "poll", unavailable)
                await pipeline.run(job_id)
            async with factory() as session:
                job = await session.get(KnowledgeIngestionJob, job_id)
                assert job.stage == (
                    IngestionStage.TERMINAL_FAILED if terminal else IngestionStage.RETRYABLE_FAILED
                )
                assert (
                    await load_operation_checkpoint(session, job_id)
                ).checkpoint.stage == job.stage
            await service.retry_ingestion(job_id, uuid4())
            await pipeline.run(job_id)
            async with factory() as session:
                assert (
                    await session.get(KnowledgeIngestionJob, job_id)
                ).stage == IngestionStage.PUBLISHED
            assert mineru.submits == 1 and mineru.downloads == 1
        finally:
            await engine.dispose()

    run(exercise())


def test_unprepared_staged_receipt_cannot_reach_provider(postgres_url, tmp_path):
    async def exercise():
        (
            engine,
            factory,
            _store,
            _reader,
            _writer,
            mineru,
            provider,
            vectors,
            service,
            _runner,
            pipeline,
        ) = await setup(postgres_url, tmp_path)
        try:
            job_id = await accept(factory, service, tmp_path)
            async with factory.begin() as session:
                job = await session.get(KnowledgeIngestionJob, job_id)
                job.stage = IngestionStage.STAGED
                job.source_revision_id = None
            await pipeline.run(job_id)
            async with factory() as session:
                job = await session.get(KnowledgeIngestionJob, job_id)
                assert job.stage == IngestionStage.TERMINAL_FAILED
                assert job.safe_error_category == "artifact_integrity_failed"
            assert mineru.submits == provider.calls == vectors.upserts == 0
        finally:
            await engine.dispose()

    run(exercise())


def test_failed_new_parse_keeps_previous_valid_canonical_in_global_snapshot(
    postgres_url, tmp_path, monkeypatch
):
    async def exercise():
        from src.modules.knowledge import crud
        from src.modules.knowledge.enums import KnowledgeErrorCategory
        from src.modules.knowledge.integrations.mineru import MinerUProviderError
        from src.modules.knowledge.models import KnowledgeDocument

        (
            engine,
            factory,
            _store,
            reader,
            _writer,
            mineru,
            _provider,
            _vectors,
            service,
            _runner,
            pipeline,
        ) = await setup(postgres_url, tmp_path)
        try:
            first_id = await accept(factory, service, tmp_path)
            await pipeline.run(first_id)
            async with factory() as session:
                first = await session.get(KnowledgeIngestionJob, first_id)
                base_id, doc_id, canonical_id = (
                    first.knowledge_base_id,
                    first.document_id,
                    first.candidate_canonical_id,
                )
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                pointer, revision, hwm = (
                    catalog.current_generation_id,
                    catalog.revision,
                    catalog.high_water_mark,
                )
            pdf = PdfWriter()
            pdf.add_blank_page(width=80, height=40)
            with (tmp_path / "source-0.pdf").open("wb") as target:
                pdf.write(target)
            result = await service.accept_local_files(
                base_id,
                LocalFileIngestionRequest(
                    idempotency_key=uuid4(),
                    files=(
                        LocalFileSelection(ordinal=0, selected_path=str(tmp_path / "source-0.pdf")),
                    ),
                ),
            )
            new_id = result[0].id

            async def failed(submission):
                raise MinerUProviderError(KnowledgeErrorCategory.MINERU_PARSE_FAILED)

            with monkeypatch.context() as patch:
                patch.setattr(mineru, "poll", failed)
                await pipeline.run(new_id)
            async with factory.begin() as session:
                newer = await session.get(KnowledgeIngestionJob, new_id)
                assert newer.stage == IngestionStage.TERMINAL_FAILED
                assert newer.document_id == doc_id
                assert newer.candidate_canonical_id != canonical_id
                assert (await crud.current_canonical(session, doc_id)).id == canonical_id
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert (
                    catalog.current_generation_id,
                    catalog.revision,
                    catalog.high_water_mark,
                ) == (pointer, revision, hwm)
                canonical = await session.get(CanonicalRevision, canonical_id)
                manifest = await reader.load_manifest(canonical)
                assert (
                    reader.read_body(manifest.blocks[0]).block.text
                    == "Complete engineering statement"
                )
                # Failure projection is not a visibility revocation. G2's live
                # eligibility must retain this already published valid head.
                document = await session.get(KnowledgeDocument, doc_id)
                document.state = "failed"
            third_id = await accept(factory, service, tmp_path, ordinal=2)
            await pipeline.run(third_id)
            async with factory() as session:
                third = await session.get(KnowledgeIngestionJob, third_id)
                assert third.stage == IngestionStage.PUBLISHED
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                current = set(
                    (
                        await session.scalars(
                            select(GenerationCanonicalRevision.canonical_revision_id).where(
                                GenerationCanonicalRevision.generation_id
                                == catalog.current_generation_id
                            )
                        )
                    ).all()
                )
                assert current == {canonical_id, third.candidate_canonical_id}
                assert catalog.high_water_mark == hwm
        finally:
            await engine.dispose()

    run(exercise())


def test_parse_save_preserves_other_operation_owned_recovery_files(postgres_url, tmp_path):
    async def exercise():
        from src.modules.knowledge import crud
        from src.modules.knowledge.artifacts.store import _filesystem_path
        from src.modules.knowledge.ingestion.pipeline import _pipeline_job

        (
            engine,
            factory,
            store,
            _reader,
            _writer,
            _mineru,
            _provider,
            _vectors,
            service,
            runner,
            _pipeline,
        ) = await setup(postgres_url, tmp_path)
        try:
            job_id = await accept(factory, service, tmp_path)
            sentinel = _filesystem_path(
                store.root / "staging" / str(job_id) / "retained-recovery.dat"
            )
            sentinel.parent.mkdir(parents=True, exist_ok=True)
            sentinel.write_bytes(b"operation owned evidence")
            async with factory() as session:
                job = _pipeline_job(await session.get(KnowledgeIngestionJob, job_id))
            async with crud.operation_claim(factory, job_id):
                await runner.advance(job)
            async with factory() as session:
                assert (
                    await session.get(KnowledgeIngestionJob, job_id)
                ).stage == IngestionStage.ARTIFACTS_SAVED
            assert sentinel.read_bytes() == b"operation owned evidence"
        finally:
            await engine.dispose()

    run(exercise())


class SegmentedMinerU(MinerU):
    def __init__(self):
        super().__init__()
        self.submitted_ids = []
        self.polled_groups = []

    async def submit_file(self, segment):
        self.submitted_ids.append(segment.data_id)
        return await super().submit_file(segment)

    async def submit_files(self, segments):
        self.submits += 1
        self.submitted_ids.extend(segment.data_id for segment in segments)
        return tuple(
            MinerUSubmission(segment.data_id, f"batch-{self.submits}") for segment in segments
        )

    async def poll_batch(self, submissions):
        self.polled_groups.append(tuple(item.data_id for item in submissions))
        return {item.data_id: await self.poll(item) for item in submissions}

    async def save_all(self, submission, destination, *, status=None):
        # A repeated download of one immutable cloud result has identical bytes.
        self.downloads += 1
        destination.mkdir(parents=True)
        archive = destination / "result.zip"
        with zipfile.ZipFile(archive, "w") as target:
            for name, data in (
                ("document.md", "# Timber\n\nComplete engineering statement"),
                (
                    "document_content_list.json",
                    '[{"type":"text","page_idx":0,"text":"Complete engineering statement"}]',
                ),
            ):
                target.writestr(zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0)), data)
        return MinerUArtifactSet(archive)


async def accept_segmented(factory, service, tmp_path, monkeypatch):
    import src.modules.knowledge.service as service_module
    from src.modules.knowledge.ingestion.sources.pdf_segments import PdfSegmenter

    base = uuid4()
    async with factory.begin() as session:
        session.add(KnowledgeBase(id=base, name="Three real PDF segments"))
    pdf = PdfWriter()
    for page in range(3):
        pdf.add_blank_page(width=30 + page, height=40)
    path = tmp_path / "three-pages.pdf"
    with path.open("wb") as stream:
        pdf.write(stream)
    # Real source preparation with a small synthetic segmentation ceiling.
    with monkeypatch.context() as patch:
        patch.setattr(
            service_module, "PdfSegmenter", partial(PdfSegmenter, page_ceiling=1, overlap_pages=0)
        )
        accepted = await service.accept_local_files(
            base,
            LocalFileIngestionRequest(
                idempotency_key=uuid4(),
                files=(LocalFileSelection(ordinal=0, selected_path=str(path)),),
            ),
        )
    assert accepted[0].stage == IngestionStage.SOURCE_PREPARED
    return accepted[0].id


@pytest.mark.parametrize(("crash_after", "after_download"), [(2, False), (3, False), (3, True)])
def test_multisegment_resume_submits_missing_prepared_segments_once(
    postgres_url, tmp_path, monkeypatch, crash_after, after_download
):
    async def exercise():
        from dataclasses import replace

        from src.modules.knowledge.ingestion.pipeline import _pipeline_job
        from src.modules.knowledge.ingestion.stages import parse as parse_module

        monkeypatch.setattr(
            parse_module,
            "MINERU_POLICY",
            replace(parse_module.MINERU_POLICY, max_batch_files=crash_after),
        )

        (
            engine,
            factory,
            _store,
            reader,
            _writer,
            _mineru,
            _provider,
            _vectors,
            service,
            runner,
            pipeline,
        ) = await setup(postgres_url, tmp_path)
        mineru = SegmentedMinerU()
        runner.parse_stage.mineru = mineru
        try:
            job_id = await accept_segmented(factory, service, tmp_path, monkeypatch)
            async with factory() as session:
                job = _pipeline_job(await session.get(KnowledgeIngestionJob, job_id))
            prepared = runner.sources.load_files(job)
            expected = tuple(s.data_id for s in prepared)
            assert len(expected) == 3 and len(set(expected)) == 3
            persist = runner.parse_stage._persist_submitted
            persist_segment = runner.parse_stage._persist_segment

            async def crash_after_submission(job_id, submissions, generation, *, model, data_ids):
                await persist(job_id, submissions, generation, model=model, data_ids=data_ids)
                if len(submissions) == crash_after:
                    raise asyncio.CancelledError

            async def crash_after_download(job, submission, records):
                await persist_segment(job, submission, records)
                raise asyncio.CancelledError

            with monkeypatch.context() as patch:
                if after_download:
                    patch.setattr(runner.parse_stage, "_persist_segment", crash_after_download)
                else:
                    patch.setattr(runner.parse_stage, "_persist_submitted", crash_after_submission)
                with pytest.raises(asyncio.CancelledError):
                    await pipeline.run(job_id)
            async with factory() as session:
                row = await session.get(KnowledgeIngestionJob, job_id)
                assert row.stage == IngestionStage.MINERU_SUBMITTED
                assert set(row.provider_request_ids_json["mineru"]) == set(expected[:crash_after])
            assert mineru.submitted_ids == list(expected[:crash_after])
            await pipeline.run(job_id)
            assert mineru.submitted_ids == list(expected)
            assert mineru.submits == (2 if crash_after == 2 else 1)
            assert mineru.downloads == 3
            assert mineru.polled_groups == (
                [expected, expected[1:]] if after_download else [expected[:crash_after]]
            )
            async with factory() as session:
                row = await session.get(KnowledgeIngestionJob, job_id)
                assert row.stage == IngestionStage.PUBLISHED
                assert set(row.provider_request_ids_json["mineru"]) == set(expected)
                canonical = await session.get(CanonicalRevision, row.candidate_canonical_id)
                manifest = await reader.load_manifest(canonical)
                assert {b.location.physical_page for b in manifest.blocks} == {1, 2, 3}
                assert len(manifest.blocks) == len(manifest.inventory.objects) == 3
                sealed = await sealed_generation(session, job_id)
                assert sealed.coverage == "complete"
                assert not any("source_page_missing" in gap for gap in sealed.coverage_gaps)
                assert (await session.get(KnowledgeGenerationCatalog, 1)).revision == 1
        finally:
            await engine.dispose()

    run(exercise())


def test_saved_file_resume_requires_complete_verified_prepared_list(
    postgres_url, tmp_path, monkeypatch
):
    async def exercise():
        from src.modules.knowledge import crud
        from src.modules.knowledge.ingestion.pipeline import _pipeline_job
        from src.modules.knowledge.ingestion.stages.parse import MinerUStageError

        (
            engine,
            factory,
            _store,
            _reader,
            _writer,
            _mineru,
            _provider,
            _vectors,
            service,
            runner,
            _pipeline,
        ) = await setup(postgres_url, tmp_path)
        mineru = SegmentedMinerU()
        runner.parse_stage.mineru = mineru
        try:
            job_id = await accept_segmented(factory, service, tmp_path, monkeypatch)
            async with factory() as session:
                job = _pipeline_job(await session.get(KnowledgeIngestionJob, job_id))
            prepared = runner.sources.load_files(job)
            async with crud.operation_claim(factory, job_id):
                await runner.advance(job)
                with pytest.raises(MinerUStageError):
                    await runner.parse_stage.resume(job_id, job.ids, generation=job.generation)
                for incomplete in ((), prepared[:-1], (prepared[0],) * len(prepared)):
                    with pytest.raises(MinerUStageError):
                        await runner.parse_stage.resume(
                            job_id, job.ids, segments=incomplete, generation=job.generation
                        )
                result = await runner.parse_stage.resume(
                    job_id, job.ids, segments=prepared, generation=job.generation
                )
                assert {
                    r.relative_path.parts[1]
                    for r in result.records
                    if r.relative_path.parts[0] == "mineru"
                } == {s.data_id for s in prepared}
            assert mineru.submits == 1 and mineru.downloads == 3
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("receipt", ["submission", "artifact_manifest"])
def test_saved_multisegment_receipt_cannot_omit_a_prepared_source(
    postgres_url, tmp_path, monkeypatch, receipt
):
    async def exercise():
        from src.modules.knowledge import crud
        from src.modules.knowledge.ingestion.pipeline import _pipeline_job

        (
            engine,
            factory,
            _store,
            _reader,
            _writer,
            _mineru,
            provider,
            vectors,
            service,
            runner,
            pipeline,
        ) = await setup(postgres_url, tmp_path)
        mineru = SegmentedMinerU()
        runner.parse_stage.mineru = mineru
        try:
            job_id = await accept_segmented(factory, service, tmp_path, monkeypatch)
            async with factory() as session:
                job = _pipeline_job(await session.get(KnowledgeIngestionJob, job_id))
            expected = tuple(s.data_id for s in runner.sources.load_files(job))
            async with crud.operation_claim(factory, job_id):
                await runner.advance(job)
            async with factory.begin() as session:
                row = await session.get(KnowledgeIngestionJob, job_id)
                assert row.stage == IngestionStage.ARTIFACTS_SAVED
                if receipt == "submission":
                    submissions = dict(row.provider_request_ids_json["mineru"])
                    submissions.pop(expected[-1])
                    row.provider_request_ids_json = {"mineru": submissions}
                else:
                    row.checkpoint_json = {
                        **row.checkpoint_json,
                        "mineruArtifacts": [
                            r
                            for r in row.checkpoint_json["mineruArtifacts"]
                            if not r["relativePath"].startswith(f"mineru/{expected[-1]}/")
                        ],
                    }
            await pipeline.run(job_id)
            async with factory() as session:
                row = await session.get(KnowledgeIngestionJob, job_id)
                assert row.stage == IngestionStage.TERMINAL_FAILED
                assert row.safe_error_category == "artifact_integrity_failed"
                assert await session.get(CanonicalRevision, row.candidate_canonical_id) is None
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id is None
            assert mineru.submits == 1 and mineru.downloads == 3
            assert provider.calls == vectors.upserts == 0
        finally:
            await engine.dispose()

    run(exercise())
