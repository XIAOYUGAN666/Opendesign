from __future__ import annotations

import asyncio
import hashlib
from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import Path, PurePosixPath
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.modules.knowledge.artifacts.manifest import SourceInventory
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore, _filesystem_path
from src.modules.knowledge.composition import EmbeddingBatch, ProviderObservation
from src.modules.knowledge.enums import IngestionStage, SourceKind
from src.modules.knowledge.ingestion.checkpoints import load_operation_checkpoint
from src.modules.knowledge.ingestion.stages.embed import EmbeddingRecoveryCache, EmbeddingStage
from src.modules.knowledge.ingestion.stages.indexing import KnowledgeIndexingStage
from src.modules.knowledge.models import (
    IndexGeneration,
    KnowledgeBase,
    KnowledgeDocument,
    KnowledgeGenerationCatalog,
    KnowledgeIngestionJob,
    KnowledgeMutation,
)
from src.modules.knowledge.publication import PublicationService
from src.modules.knowledge.representation.builder import RepresentationBuilder
from src.modules.knowledge.representation.canonical import CanonicalReader, CanonicalWriter
from src.modules.knowledge.representation.types import IndexCoverage
from src.modules.knowledge.retrieval.profile import RepresentationProfile
from tests.unit.modules.knowledge.test_canonical_representation import body


def run(coro):
    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        return runner.run(coro)


@pytest.fixture
def database(postgres_url):
    cfg = Config(str(Path(__file__).resolve().parents[3] / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", str(postgres_url).replace("%", "%%"))
    command.upgrade(cfg, "head")
    return str(postgres_url)


class Provider:
    def __init__(self, *, fail=False):
        self.calls = 0
        self.fail = fail

    async def embed_text(self, items, *, query, guard=None):
        self.calls += 1
        return EmbeddingBatch(
            {} if self.fail else {i.id: (0.1,) * 2048 for i in items},
            {i.id: "provider_unavailable" for i in items} if self.fail else {},
            (ProviderObservation("text-embedding-v4", 1),),
        )

    async def embed_visual(self, items, *, query, guard=None):
        raise AssertionError("synthetic non-PDF fixture has no visual input")


class VectorStore:
    def __init__(self):
        self.points = {}
        self.upserts = 0

    async def ensure_generation(self, *, generation_id, profile):
        self.points.setdefault(generation_id, {})

    async def read_reusable_embeddings(self, manifest, *, generation_id):
        return None

    async def upsert_representations(self, manifest, embeddings, *, generation_id):
        self.upserts += 1
        self.points[generation_id].update(
            {u.representation_id: u.searchable_text for u in manifest.units}
        )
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


async def fixture(url, tmp_path, *, fail=False, embedding=None, vector_store=None):
    from src.modules.knowledge.generation import GenerationCoordinator

    engine = create_async_engine(url)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=100_000)
    reader = CanonicalReader(factory, store)
    provider = Provider(fail=fail)
    vectors = vector_store or VectorStore()
    embed = embedding or EmbeddingStage(provider, store, EmbeddingRecoveryCache(store))
    coordinator = GenerationCoordinator(
        factory,
        store,
        reader,
        RepresentationBuilder(reader, store),
        embed,
        KnowledgeIndexingStage(vectors),
    )
    return engine, factory, store, provider, vectors, coordinator


async def candidate(
    factory, store, *, base=None, document=None, parent=None, text="first", template=None
):
    base = base or uuid4()
    document = document or uuid4()
    ids = ArtifactIds(base, document, uuid4())
    async with factory.begin() as session:
        if await session.get(KnowledgeBase, base) is None:
            session.add(KnowledgeBase(id=base, name="fixture"))
            await session.flush()
        if await session.get(KnowledgeDocument, document) is None:
            session.add(
                KnowledgeDocument(
                    id=document,
                    knowledge_base_id=base,
                    source_kind="local_file",
                    source_identity_sha256=hashlib.sha256(document.bytes).hexdigest(),
                    display_name="synthetic",
                    enabled=True,
                )
            )
    record = store.write_immutable(
        ids, PurePosixPath("source/original.bin"), BytesIO(b"source " + document.bytes)
    )
    writer = CanonicalWriter(factory, store)
    async with factory.begin() as session:
        source = await writer.register_source(
            session,
            source_revision_id=uuid4(),
            ids=ids,
            source=record,
            media_type="application/octet-stream",
            source_kind=SourceKind.LOCAL_FILE,
        )
    item = template if template is not None else body()
    item = item.model_copy(update={"block": item.block.model_copy(update={"text": text})})
    canonical = await writer.write(
        operation_id=uuid4(),
        canonical_revision_id=ids.version_id,
        source_revision_id=source.id,
        source_reference=store.reference(ids, record),
        parser_version="test",
        normalizer_version="test",
        inventory=SourceInventory(objects=(), status="unknown", gaps=("source_inventory_unknown",)),
        blocks=(item,),
        assets=(),
        parent_canonical_revision_id=parent,
    )
    job = KnowledgeIngestionJob(
        id=uuid4(),
        knowledge_base_id=base,
        document_id=document,
        source_revision_id=source.id,
        candidate_canonical_id=canonical.id,
        source_kind="local_file",
        idempotency_key=uuid4(),
        display_name="fixture",
        stage=IngestionStage.NORMALIZED,
        generation=uuid4(),
        checkpoint_json={"artifactManifestSha256": "a" * 64},
    )
    async with factory.begin() as session:
        session.add(job)
    return job, canonical


async def ready(coordinator, job, canonical, profile=None):
    pending = await coordinator.prepare(
        operation_id=job.id,
        source_revision_id=canonical.source_revision_id,
        canonical_revision_id=canonical.id,
        profile=profile or RepresentationProfile(version="test", chunking_version="test"),
    )
    coverage = await coordinator.index(operation_id=job.id, manifest=pending)
    final = await coordinator.mark_ready(operation_id=job.id, manifest=pending, coverage=coverage)
    return final


async def publish(factory, store, job, manifest):
    async with factory.begin() as session:
        loaded = await load_operation_checkpoint(session, job.id)
        receipt = await PublicationService(factory, store).publish_generation_in_transaction(
            session,
            manifest,
            expected_catalog_revision=loaded.checkpoint.generation_reservation.expected_catalog_revision,
            operation_id=job.id,
        )
        operation = await session.get(KnowledgeIngestionJob, job.id)
        operation.stage = IngestionStage.PUBLISHED
        return receipt


def test_full_snapshot_reservation_ready_and_same_transaction_publication(database, tmp_path):
    async def exercise():
        engine, factory, store, _provider, vectors, coordinator = await fixture(database, tmp_path)
        try:
            job1, can1 = await candidate(factory, store)
            m1 = await ready(coordinator, job1, can1)
            r1 = await publish(factory, store, job1, m1)
            job2, can2 = await candidate(factory, store)
            pending = await coordinator.prepare(
                operation_id=job2.id,
                source_revision_id=can2.source_revision_id,
                canonical_revision_id=can2.id,
                profile=m1.profile,
            )
            async with factory() as session:
                assert await session.get(IndexGeneration, pending.generation_id) is None
                checkpoint = (await load_operation_checkpoint(session, job2.id)).checkpoint
                assert {x.document_id for x in checkpoint.generation_reservation.canonical_map} == {
                    can1.document_id,
                    can2.document_id,
                }
            coverage = await coordinator.index(operation_id=job2.id, manifest=pending)
            final = await coordinator.mark_ready(
                operation_id=job2.id, manifest=pending, coverage=coverage
            )
            assert {x.canonical_revision_id for x in final.canonical_revisions} == {
                can1.id,
                can2.id,
            }
            assert final.coverage == "partial" and final.coverage_gaps
            assert sum(a.relative_path.endswith("/manifest.json") for a in final.asset_refs) == 2
            with pytest.raises(RuntimeError, match="rollback"):
                async with factory.begin() as session:
                    await PublicationService(factory, store).publish_generation_in_transaction(
                        session,
                        final,
                        expected_catalog_revision=r1.catalog_revision,
                        operation_id=job2.id,
                    )
                    raise RuntimeError("rollback")
            async with factory() as session:
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id == m1.generation_id
                assert (
                    await load_operation_checkpoint(session, job2.id)
                ).checkpoint.publication_receipt is None
            receipt = await publish(factory, store, job2, final)
            assert receipt.catalog_revision == 2
            # Retry an older terminal operation after a newer publication never rolls back the catalog.
            assert await publish(factory, store, job1, m1) == r1
            async with factory() as session:
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id == final.generation_id
            assert len(vectors.points[final.generation_id]) == 1
        finally:
            await engine.dispose()

    run(exercise())


def test_concurrent_upload_rebases_catalog_without_rewriting_verified_partitions(
    database, tmp_path
):
    from src.modules.knowledge.generation import GenerationConflict

    async def exercise():
        engine, factory, store, provider, vectors, coordinator = await fixture(database, tmp_path)
        try:
            base = uuid4()
            original, original_revision = await candidate(factory, store, base=base)
            first = await ready(coordinator, original, original_revision)
            await publish(factory, store, original, first)
            job_a, revision_a = await candidate(factory, store, base=base)
            job_b, revision_b = await candidate(factory, store, base=base)

            async def prepare(job, revision):
                return await coordinator.prepare(
                    operation_id=job.id,
                    source_revision_id=revision.source_revision_id,
                    canonical_revision_id=revision.id,
                    profile=first.profile,
                )

            pending = await prepare(job_b, revision_b)
            added = await ready(coordinator, job_a, revision_a)
            await publish(factory, store, job_a, added)
            coverage = await coordinator.index(operation_id=job_b.id, manifest=pending)
            assert {item.canonical_revision_id for item in coverage} == {revision_b.id}
            effects = (vectors.upserts, provider.calls)
            with pytest.raises(GenerationConflict):
                await coordinator.mark_ready(
                    operation_id=job_b.id, manifest=pending, coverage=coverage
                )
            rebased = await prepare(job_b, revision_b)
            final = await coordinator.finalize_index(operation_id=job_b.id, manifest=rebased)
            assert (vectors.upserts, provider.calls) == effects
            assert set(final.indexed_canonical_revision_ids) == {
                original_revision.id,
                revision_a.id,
                revision_b.id,
            }
            await publish(factory, store, job_b, final)
        finally:
            await engine.dispose()

    run(exercise())


def test_partial_dense_failure_remains_payload_only_and_durable(database, tmp_path):
    async def exercise():
        engine, factory, store, provider, vectors, coordinator = await fixture(
            database, tmp_path, fail=True
        )
        try:
            job, canonical = await candidate(factory, store)
            manifest = await ready(coordinator, job, canonical)
            assert vectors.points[manifest.generation_id]
            async with factory() as session:
                reservation = (
                    await load_operation_checkpoint(session, job.id)
                ).checkpoint.generation_reservation
                assert all(
                    not p.coverage.indexed_representation_ids for p in reservation.partitions
                )
                assert all(p.coverage.failures for p in reservation.partitions)
                assert all(p.attempts[-1].cache_record for p in reservation.partitions)
            assert any("provider_unavailable" in g for g in manifest.coverage_gaps)
            calls = provider.calls
            await coordinator.index(operation_id=job.id, manifest=manifest)
            assert provider.calls == calls
        finally:
            await engine.dispose()

    run(exercise())


def test_missing_oversize_index_item_publishes_durable_partial(database, tmp_path):
    class OversizeVectors(VectorStore):
        async def upsert_representations(self, manifest, embeddings, *, generation_id):
            return await self.verify_representations(
                manifest, embeddings, generation_id=generation_id
            )

        async def verify_representations(self, manifest, embeddings, *, generation_id):
            return IndexCoverage(
                generation_id=generation_id,
                canonical_revision_id=manifest.canonical_revision_id,
                expected_representation_ids=tuple(u.representation_id for u in manifest.units),
                indexed_representation_ids=(),
                failures={
                    str(u.representation_id): "index_payload_too_large" for u in manifest.units
                },
            )

    async def exercise():
        engine, factory, store, _, vectors, coordinator = await fixture(
            database, tmp_path, vector_store=OversizeVectors()
        )
        try:
            job, canonical = await candidate(factory, store)
            final = await ready(coordinator, job, canonical)
            assert final.coverage == "partial"
            assert any("index_payload_too_large" in gap for gap in final.coverage_gaps)
            await publish(factory, store, job, final)
            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.current_generation_id == final.generation_id
                loaded = await load_operation_checkpoint(session, job.id)
                partitions = loaded.checkpoint.generation_reservation.partitions
                assert all(
                    not p.coverage.indexed_representation_ids and p.coverage.failures
                    for p in partitions
                )
                assert loaded.checkpoint.publication_receipt is not None
            assert vectors.points[final.generation_id] == {}
        finally:
            await engine.dispose()

    run(exercise())


def test_orphan_cache_attempt_is_preserved_and_recovery_reserves_fresh_name(
    database, tmp_path, monkeypatch
):
    async def exercise():
        engine, factory, store, provider, vectors, coordinator = await fixture(database, tmp_path)
        try:
            job, canonical = await candidate(factory, store)
            manifest = await coordinator.prepare(
                operation_id=job.id,
                source_revision_id=canonical.source_revision_id,
                canonical_revision_id=canonical.id,
                profile=RepresentationProfile(version="test", chunking_version="test"),
            )
            save = coordinator._save

            async def crash_after_cache(operation_id, reservation):
                if any(p.attempts and p.attempts[-1].cache_record for p in reservation.partitions):
                    raise RuntimeError("crash before trusted record")
                await save(operation_id, reservation)

            monkeypatch.setattr(coordinator, "_save", crash_after_cache)
            with pytest.raises(RuntimeError, match="before trusted record"):
                await coordinator.index(operation_id=job.id, manifest=manifest)
            directory = store.root / "staging" / str(job.id) / "embedding-batches"
            orphan = next(directory.glob("*.json"))
            orphan_bytes = orphan.read_bytes()
            async with factory() as session:
                progress = (
                    await load_operation_checkpoint(session, job.id)
                ).checkpoint.generation_reservation.partitions[0]
                assert len(progress.attempts) == 1 and progress.attempts[0].cache_record is None
                assert await session.get(IndexGeneration, manifest.generation_id) is None
            monkeypatch.setattr(coordinator, "_save", save)
            await coordinator.index(operation_id=job.id, manifest=manifest)
            async with factory() as session:
                progress = (
                    await load_operation_checkpoint(session, job.id)
                ).checkpoint.generation_reservation.partitions[0]
                assert len(progress.attempts) == 2
                assert progress.attempts[0].batch_name != progress.attempts[1].batch_name
                assert progress.attempts[1].cache_record is not None
            assert orphan.read_bytes() == orphan_bytes
            assert len(tuple(directory.glob("*.json"))) == 2
            assert provider.calls == 2
            assert vectors.upserts == 1
        finally:
            await engine.dispose()

    run(exercise())


def test_after_upsert_crash_reuses_trusted_batch_without_provider(database, tmp_path, monkeypatch):
    async def exercise():
        engine, factory, store, provider, vectors, coordinator = await fixture(database, tmp_path)
        try:
            job, canonical = await candidate(factory, store)
            manifest = await coordinator.prepare(
                operation_id=job.id,
                source_revision_id=canonical.source_revision_id,
                canonical_revision_id=canonical.id,
                profile=RepresentationProfile(version="test", chunking_version="test"),
            )
            index = vectors.upsert_representations

            async def crash(*args, **kwargs):
                await index(*args, **kwargs)
                raise RuntimeError("crash after upsert")

            monkeypatch.setattr(vectors, "upsert_representations", crash)
            with pytest.raises(RuntimeError, match="after upsert"):
                await coordinator.index(operation_id=job.id, manifest=manifest)
            calls = provider.calls
            monkeypatch.setattr(vectors, "upsert_representations", index)
            coverage = await coordinator.index(operation_id=job.id, manifest=manifest)
            assert provider.calls == calls and vectors.upserts == 2

            async def unexpected_readback(*args, **kwargs):
                pytest.fail("recovery must reuse already acknowledged partition coverage")

            with monkeypatch.context() as patch:
                patch.setattr(vectors, "verify_representations", unexpected_readback)
                assert await coordinator.index(operation_id=job.id, manifest=manifest) == coverage
            final = await coordinator.mark_ready(
                operation_id=job.id, manifest=manifest, coverage=coverage
            )
            assert (
                await coordinator.mark_ready(operation_id=job.id, manifest=final, coverage=coverage)
                == final
            )
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("invalidation", ["watermark", "catalog", "base", "document", "attempt"])
def test_staging_is_independent_but_publication_obeys_catalog_fence(
    database, tmp_path, invalidation
):
    from src.modules.knowledge.generation import GenerationConflict
    from src.modules.knowledge.ingestion.checkpoints import relevant_generation_reservations

    async def exercise():
        engine, factory, store, provider, vectors, coordinator = await fixture(database, tmp_path)
        try:
            job_a, can_a = await candidate(factory, store)
            manifest_a = await ready(coordinator, job_a, can_a)
            await publish(factory, store, job_a, manifest_a)
            job_b, can_b = await candidate(factory, store)
            pending = await coordinator.prepare(
                operation_id=job_b.id,
                source_revision_id=can_b.source_revision_id,
                canonical_revision_id=can_b.id,
                profile=manifest_a.profile,
            )
            async with factory.begin() as session:
                reservations = await relevant_generation_reservations(
                    session, job_a.knowledge_base_id, document_id=can_a.document_id
                )
                assert (job_b.id, pending.generation_id) in {
                    (owner, r.generation_id) for owner, r in reservations
                }
                if invalidation in {"watermark", "catalog"}:
                    catalog = await session.get(KnowledgeGenerationCatalog, 1)
                    if invalidation == "watermark":
                        catalog.high_water_mark += 1
                    else:
                        catalog.revision += 1
                elif invalidation == "base":
                    (await session.get(KnowledgeBase, job_a.knowledge_base_id)).state = "deleting"
                elif invalidation == "document":
                    (await session.get(KnowledgeDocument, can_a.document_id)).enabled = False
                else:
                    (await session.get(KnowledgeIngestionJob, job_b.id)).generation = uuid4()
            calls, upserts = provider.calls, vectors.upserts
            if invalidation == "attempt":
                with pytest.raises(GenerationConflict):
                    await coordinator.index(operation_id=job_b.id, manifest=pending)
                assert (provider.calls, vectors.upserts) == (calls, upserts)
            else:
                coverage = await coordinator.index(operation_id=job_b.id, manifest=pending)
                assert {item.canonical_revision_id for item in coverage} == {can_b.id}
                with pytest.raises(GenerationConflict):
                    await coordinator.mark_ready(
                        operation_id=job_b.id, manifest=pending, coverage=coverage
                    )
            async with factory() as session:
                assert await session.get(IndexGeneration, pending.generation_id) is None
        finally:
            await engine.dispose()

    run(exercise())


def test_stale_source_parent_requires_explicit_rebase_and_preserves_newer_edit(database, tmp_path):
    from src.modules.knowledge.generation import GenerationConflict

    async def exercise():
        engine, factory, store, _provider, _vectors, coordinator = await fixture(database, tmp_path)
        try:
            job1, can1 = await candidate(factory, store)
            manifest1 = await ready(coordinator, job1, can1)
            await publish(factory, store, job1, manifest1)
            old_job, old_can = await candidate(
                factory,
                store,
                base=job1.knowledge_base_id,
                document=can1.document_id,
                parent=can1.id,
                text="older candidate",
            )
            new_job, new_can = await candidate(
                factory,
                store,
                base=job1.knowledge_base_id,
                document=can1.document_id,
                parent=can1.id,
                text="newer edit",
            )
            manifest2 = await ready(coordinator, new_job, new_can)
            await publish(factory, store, new_job, manifest2)
            with pytest.raises(GenerationConflict, match="parent stale"):
                await coordinator.prepare(
                    operation_id=old_job.id,
                    source_revision_id=old_can.source_revision_id,
                    canonical_revision_id=old_can.id,
                    profile=manifest1.profile,
                )
            async with factory() as session:
                from src.modules.knowledge.crud import current_canonical

                assert (await current_canonical(session, can1.document_id)).id == new_can.id
                assert (
                    await load_operation_checkpoint(session, old_job.id)
                ).checkpoint.generation_reservation is None
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("tamper", ["coverage", "asset", "manifest"])
def test_ready_and_publish_refuse_untrusted_receipts_and_refs(database, tmp_path, tamper):
    from src.modules.knowledge.generation import GenerationConflict
    from src.modules.knowledge.publication import GenerationNotReady

    async def exercise():
        engine, factory, store, _provider, _vectors, coordinator = await fixture(database, tmp_path)
        try:
            job, canonical = await candidate(factory, store)
            pending = await coordinator.prepare(
                operation_id=job.id,
                source_revision_id=canonical.source_revision_id,
                canonical_revision_id=canonical.id,
                profile=RepresentationProfile(version="test", chunking_version="test"),
            )
            coverage = await coordinator.index(operation_id=job.id, manifest=pending)
            if tamper == "coverage":
                wrong = (coverage[0].model_copy(update={"generation_id": uuid4()}),)
                with pytest.raises(GenerationConflict, match="checkpoint mismatch"):
                    await coordinator.mark_ready(
                        operation_id=job.id, manifest=pending, coverage=wrong
                    )
                async with factory() as session:
                    assert await session.get(IndexGeneration, pending.generation_id) is None
                return
            final = await coordinator.mark_ready(
                operation_id=job.id, manifest=pending, coverage=coverage
            )
            if tamper == "manifest":
                forged = final.model_copy(update={"asset_refs": final.asset_refs[:-1]})
                with pytest.raises(GenerationConflict):
                    await coordinator.mark_ready(
                        operation_id=job.id, manifest=forged, coverage=coverage
                    )
            else:
                artifact = next(
                    a for a in final.asset_refs if a.relative_path.endswith("/manifest.json")
                )
                ids = ArtifactIds(
                    artifact.knowledge_base_id, artifact.document_id, artifact.version_id
                )
                path = _filesystem_path(store.version_root(ids) / artifact.relative_path)
                path.chmod(0o600)
                path.write_bytes(b"tampered")
                with pytest.raises(GenerationNotReady):
                    await publish(factory, store, job, final)
            async with factory() as session:
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id is None
                assert (
                    await session.get(IndexGeneration, final.generation_id)
                ).manifest_sha256 == final.sha256
        finally:
            await engine.dispose()

    run(exercise())


def test_new_upload_does_not_reread_unrelated_published_canonical(database, tmp_path):
    async def exercise():
        engine, factory, store, provider, vectors, coordinator = await fixture(database, tmp_path)
        try:
            job_a, can_a = await candidate(factory, store)
            published = await ready(coordinator, job_a, can_a)
            await publish(factory, store, job_a, published)
            job_b, can_b = await candidate(factory, store)
            pending = await coordinator.prepare(
                operation_id=job_b.id,
                source_revision_id=can_b.source_revision_id,
                canonical_revision_id=can_b.id,
                profile=published.profile,
            )
            artifact = next(
                a
                for a in published.asset_refs
                if a.version_id == can_a.id and a.relative_path.startswith("canonical/")
            )
            path = _filesystem_path(
                store.version_root(
                    ArtifactIds(
                        artifact.knowledge_base_id, artifact.document_id, artifact.version_id
                    )
                )
                / artifact.relative_path
            )
            path.chmod(0o600)
            path.write_bytes(b"corrupt last canonical body")
            calls, upserts = provider.calls, vectors.upserts
            coverage = await coordinator.index(operation_id=job_b.id, manifest=pending)
            assert {item.canonical_revision_id for item in coverage} == {can_b.id}
            assert provider.calls == calls + 1 and vectors.upserts == upserts + 1
            with pytest.raises((RuntimeError, ValueError)):
                await coordinator.reader.load_manifest(can_a)
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("fault", ["missing", "corrupt"])
def test_publish_rejects_damaged_canonical_body_and_keeps_previous_catalog(
    database, tmp_path, fault
):
    from src.modules.knowledge.publication import GenerationNotReady

    async def exercise():
        engine, factory, store, _provider, _vectors, coordinator = await fixture(database, tmp_path)
        try:
            first_job, first = await candidate(factory, store)
            previous = await ready(coordinator, first_job, first)
            receipt = await publish(factory, store, first_job, previous)
            job, canonical = await candidate(factory, store)
            final = await ready(coordinator, job, canonical)
            artifact = next(
                ref
                for ref in final.asset_refs
                if ref.version_id == canonical.id and ref.relative_path.startswith("canonical/")
            )
            ids = ArtifactIds(artifact.knowledge_base_id, artifact.document_id, artifact.version_id)
            path = _filesystem_path(store.version_root(ids) / artifact.relative_path)
            path.chmod(0o600)
            if fault == "missing":
                path.unlink()
            else:
                path.write_bytes(b"corrupted body")
            with pytest.raises(GenerationNotReady):
                await publish(factory, store, job, final)
            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert (catalog.revision, catalog.current_generation_id) == (
                    receipt.catalog_revision,
                    previous.generation_id,
                )
                assert (await session.get(IndexGeneration, final.generation_id)).state == "ready"
                assert (
                    await load_operation_checkpoint(session, job.id)
                ).checkpoint.publication_receipt is None
        finally:
            await engine.dispose()

    run(exercise())


def test_mutation_adapter_preserves_command_root_and_candidate_history_on_rebase(
    database, tmp_path
):
    from src.modules.knowledge.artifacts.manifest import GenerationArtifact
    from src.modules.knowledge.ingestion.checkpoints import OperationCheckpointConflict

    async def exercise():
        engine, factory, store, _provider, _vectors, coordinator = await fixture(database, tmp_path)
        try:
            job, canonical = await candidate(factory, store)
            command_root = uuid4()
            reference = GenerationArtifact(
                knowledge_base_id=job.knowledge_base_id,
                document_id=canonical.document_id,
                version_id=command_root,
                relative_path="manifests/command.json",
                sha256="a" * 64,
                size_bytes=20,
            )
            operation = KnowledgeMutation(
                id=uuid4(),
                knowledge_base_id=job.knowledge_base_id,
                document_id=canonical.document_id,
                idempotency_key=uuid4(),
                command_sha256="b" * 64,
                command_json={
                    "scope": "chunk_revision",
                    "ready": False,
                    "command_reference": reference.model_dump(mode="json"),
                },
                expected_revisions_json={},
                candidate_canonical_id=canonical.id,
                state="queued",
                result_json={"items": [{"status": "applied"}]},
            )
            async with factory.begin() as session:
                session.add(operation)
            profile = RepresentationProfile(version="test", chunking_version="test")
            with pytest.raises(OperationCheckpointConflict, match="command is not ready"):
                await coordinator.prepare(
                    operation_id=operation.id,
                    source_revision_id=canonical.source_revision_id,
                    canonical_revision_id=canonical.id,
                    profile=profile,
                )
            async with factory.begin() as session:
                row = await session.get(KnowledgeMutation, operation.id)
                row.command_json = {**row.command_json, "ready": True}
            first = await coordinator.prepare(
                operation_id=operation.id,
                source_revision_id=canonical.source_revision_id,
                canonical_revision_id=canonical.id,
                profile=profile,
            )
            _, next_canonical = await candidate(
                factory,
                store,
                base=job.knowledge_base_id,
                document=canonical.document_id,
                parent=canonical.id,
                text="rebased",
            )
            async with factory.begin() as session:
                row = await session.get(KnowledgeMutation, operation.id)
                row.candidate_canonical_id = next_canonical.id
            second = await coordinator.prepare(
                operation_id=operation.id,
                source_revision_id=next_canonical.source_revision_id,
                canonical_revision_id=next_canonical.id,
                profile=profile,
            )
            assert first.generation_id != second.generation_id
            async with factory() as session:
                loaded = await load_operation_checkpoint(session, operation.id)
                assert loaded.checkpoint.command_reference == reference
                assert canonical.id in loaded.checkpoint.candidate_history
                assert loaded.checkpoint.generation_history[0].generation_id == first.generation_id
                assert loaded.operation.command_json["command_reference"]["version_id"] == str(
                    command_root
                )
                assert loaded.operation.result_json["items"] == [{"status": "applied"}]
        finally:
            await engine.dispose()

    run(exercise())


def test_ready_transaction_rollback_and_original_pg_sealing_remain_atomic(
    database, tmp_path, monkeypatch
):
    from src.modules.knowledge.models import CanonicalBlock, GenerationCanonicalRevision

    async def exercise():
        engine, factory, store, _provider, _vectors, coordinator = await fixture(database, tmp_path)
        try:
            job, canonical = await candidate(factory, store)
            pending = await coordinator.prepare(
                operation_id=job.id,
                source_revision_id=canonical.source_revision_id,
                canonical_revision_id=canonical.id,
                profile=RepresentationProfile(version="test", chunking_version="test"),
            )
            coverage = await coordinator.index(operation_id=job.id, manifest=pending)
            begin = factory.begin

            @asynccontextmanager
            async def crash_before_commit():
                async with begin() as session:
                    yield session
                    raise RuntimeError("ready checkpoint commit failed")

            monkeypatch.setattr(factory, "begin", crash_before_commit)
            with pytest.raises(RuntimeError, match="commit failed"):
                await coordinator.mark_ready(
                    operation_id=job.id, manifest=pending, coverage=coverage
                )
            monkeypatch.setattr(factory, "begin", begin)
            async with factory() as session:
                assert await session.get(IndexGeneration, pending.generation_id) is None
                assert not (
                    await session.scalars(
                        select(GenerationCanonicalRevision).where(
                            GenerationCanonicalRevision.generation_id == pending.generation_id
                        )
                    )
                ).all()
                assert (
                    await load_operation_checkpoint(session, job.id)
                ).checkpoint.generation_reservation.ready_manifest_sha256 is None
            final = await coordinator.mark_ready(
                operation_id=job.id, manifest=pending, coverage=coverage
            )
            with pytest.raises(DBAPIError, match="immutable generation manifest"):
                async with factory.begin() as session:
                    row = await session.get(IndexGeneration, final.generation_id)
                    row.manifest_json = {
                        **row.manifest_json,
                        "coverage": "complete",
                        "coverage_gaps": [],
                    }
            with pytest.raises(DBAPIError, match="immutable knowledge identity"):
                async with factory.begin() as session:
                    block = await session.scalar(
                        select(CanonicalBlock).where(
                            CanonicalBlock.canonical_revision_id == canonical.id
                        )
                    )
                    block.content_sha256 = "f" * 64
            with pytest.raises(DBAPIError, match="sealed"):
                async with factory.begin() as session:
                    session.add(
                        GenerationCanonicalRevision(
                            generation_id=final.generation_id,
                            canonical_revision_id=uuid4(),
                            source_revision_id=canonical.source_revision_id,
                            document_id=canonical.document_id,
                        )
                    )
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("invalidation", ["watermark", "scope", "cancel"])
def test_final_publication_rechecks_scope_attempt_and_watermark(database, tmp_path, invalidation):
    from src.modules.knowledge.ingestion.checkpoints import OperationCheckpointConflict
    from src.modules.knowledge.publication import CatalogConflict

    async def exercise():
        engine, factory, store, _provider, _vectors, coordinator = await fixture(database, tmp_path)
        try:
            job, canonical = await candidate(factory, store)
            final = await ready(coordinator, job, canonical)
            async with factory.begin() as session:
                if invalidation == "watermark":
                    (await session.get(KnowledgeGenerationCatalog, 1)).high_water_mark += 1
                elif invalidation == "scope":
                    (await session.get(KnowledgeDocument, canonical.document_id)).enabled = False
                else:
                    (await session.get(KnowledgeIngestionJob, job.id)).stage = "canceled"
            with pytest.raises((OperationCheckpointConflict, CatalogConflict)):
                await publish(factory, store, job, final)
            async with factory() as session:
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id is None
                assert (await session.get(IndexGeneration, final.generation_id)).state == "ready"
                assert (
                    await load_operation_checkpoint(session, job.id)
                ).checkpoint.publication_receipt is None
        finally:
            await engine.dispose()

    run(exercise())


def test_publish_refreshes_operation_after_long_preverification(database, tmp_path, monkeypatch):
    from src.modules.knowledge.ingestion.checkpoints import OperationCheckpointConflict

    async def exercise():
        engine, factory, store, _provider, _vectors, coordinator = await fixture(database, tmp_path)
        try:
            job, canonical = await candidate(factory, store)
            final = await ready(coordinator, job, canonical)
            service = PublicationService(factory, store)
            verify = service._verify_assets

            async def cancel_during_verification(manifest):
                await verify(manifest)
                async with factory.begin() as other:
                    (await other.get(KnowledgeIngestionJob, job.id)).stage = "canceled"

            monkeypatch.setattr(service, "_verify_assets", cancel_during_verification)
            with pytest.raises(OperationCheckpointConflict):
                async with factory.begin() as session:
                    # A real caller may retain the row it used to choose this work.
                    operation = await session.get(KnowledgeIngestionJob, job.id)
                    assert operation.stage == "normalized"
                    await service.publish_generation_in_transaction(
                        session, final, expected_catalog_revision=0, operation_id=job.id
                    )
            async with factory() as session:
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id is None
        finally:
            await engine.dispose()

    run(exercise())


def test_prepare_never_silently_drops_an_unavailable_current_document(database, tmp_path):
    from src.modules.knowledge.generation import GenerationConflict

    async def exercise():
        engine, factory, store, _provider, _vectors, coordinator = await fixture(database, tmp_path)
        try:
            first_job, first_can = await candidate(factory, store)
            first = await ready(coordinator, first_job, first_can)
            await publish(factory, store, first_job, first)
            second_job, second_can = await candidate(factory, store)
            async with factory.begin() as session:
                (await session.get(KnowledgeDocument, first_can.document_id)).enabled = False
            with pytest.raises(GenerationConflict, match="lifecycle journal"):
                await coordinator.prepare(
                    operation_id=second_job.id,
                    source_revision_id=second_can.source_revision_id,
                    canonical_revision_id=second_can.id,
                    profile=first.profile,
                )
            async with factory() as session:
                assert (
                    await load_operation_checkpoint(session, second_job.id)
                ).checkpoint.generation_reservation is None
        finally:
            await engine.dispose()

    run(exercise())


async def rollback_operation(factory, owner, manifest, expected_revision, *, high_water_mark=None):
    from src.modules.knowledge.management import command_hash

    command = {
        "scope": "generation_rollback",
        "generation_id": str(manifest.generation_id),
        "manifest_sha256": manifest.sha256,
        "expected_catalog_revision": expected_revision,
        "high_water_mark": manifest.high_water_mark if high_water_mark is None else high_water_mark,
    }
    operation = KnowledgeMutation(
        id=uuid4(),
        knowledge_base_id=owner.knowledge_base_id,
        document_id=owner.document_id,
        idempotency_key=uuid4(),
        command_json=command,
        command_sha256=command_hash(command),
        expected_revisions_json={},
        state="queued",
    )
    async with factory.begin() as session:
        session.add(operation)
    return operation


def test_explicit_retained_generation_rollback_keeps_assets_and_replays_receipt(database, tmp_path):
    from src.modules.knowledge.publication import CatalogConflict

    async def exercise():
        engine, factory, store, _provider, _vectors, coordinator = await fixture(database, tmp_path)
        try:
            job1, can1 = await candidate(factory, store)
            first = await ready(coordinator, job1, can1)
            original_receipt = await publish(factory, store, job1, first)
            job2, can2 = await candidate(factory, store)
            second = await ready(
                coordinator,
                job2,
                can2,
                profile=first.profile.model_copy(update={"version": "rebuilt-profile"}),
            )
            assert (
                second.profile != first.profile and second.high_water_mark == first.high_water_mark
            )
            await publish(factory, store, job2, second)
            service = PublicationService(factory, store)
            # Actual ordinary owner retry replays its receipt and keeps the newer head.
            assert await publish(factory, store, job1, first) == original_receipt
            async with factory() as session:
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id == second.generation_id
            operation = await rollback_operation(factory, job1, first, 2)
            with pytest.raises(RuntimeError, match="rollback TX interrupted"):
                async with factory.begin() as session:
                    await service.rollback_generation_in_transaction(
                        session, first, expected_catalog_revision=2, operation_id=operation.id
                    )
                    raise RuntimeError("rollback TX interrupted")
            async with factory() as session:
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id == second.generation_id
                assert (await session.get(KnowledgeMutation, operation.id)).state == "queued"
                assert (
                    await load_operation_checkpoint(session, operation.id)
                ).checkpoint.publication_receipt is None
            receipt = await service.rollback_generation(
                first, expected_catalog_revision=2, operation_id=operation.id
            )
            assert receipt.generation_id == first.generation_id and receipt.catalog_revision == 3
            async with factory() as session:
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id == first.generation_id
                assert (
                    await session.get(IndexGeneration, first.generation_id)
                ).state == "published"
                assert (
                    await session.get(IndexGeneration, second.generation_id)
                ).state == "superseded"
                assert (await session.get(KnowledgeMutation, operation.id)).state == "applied"
            for artifact in (*first.asset_refs, *second.asset_refs):
                from src.modules.knowledge.representation.canonical import _reference

                with store.open_verified(_reference(artifact)):
                    pass
            job3, can3 = await candidate(factory, store)
            third = await ready(coordinator, job3, can3)
            await publish(factory, store, job3, third)
            # Both the rollback operation and old content operation replay only receipts.
            assert (
                await service.rollback_generation(
                    first, expected_catalog_revision=2, operation_id=operation.id
                )
                == receipt
            )
            assert await publish(factory, store, job1, first) == original_receipt
            async with factory() as session:
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id == third.generation_id
                assert (
                    await session.get(IndexGeneration, first.generation_id)
                ).manifest_sha256 == first.sha256
            stale = await rollback_operation(factory, job1, first, 2)
            with pytest.raises(CatalogConflict):
                await service.rollback_generation(
                    first, expected_catalog_revision=2, operation_id=stale.id
                )
        finally:
            await engine.dispose()

    run(exercise())


def test_ordinary_publication_requires_operation_and_guards_owner_terminal_transaction(
    database, tmp_path
):
    from src.modules.knowledge.ingestion.checkpoints import OperationCheckpointConflict
    from src.modules.knowledge.publication import GenerationNotReady

    async def exercise():
        engine, factory, store, _provider, _vectors, coordinator = await fixture(database, tmp_path)
        try:
            job, canonical = await candidate(factory, store)
            final = await ready(coordinator, job, canonical)
            service = PublicationService(factory, store)
            async with factory.begin() as session:
                with pytest.raises(TypeError, match="operation_id"):
                    await service.publish_generation_in_transaction(
                        session, final, expected_catalog_revision=0
                    )
            assert not hasattr(service, "publish_generation")
            async with factory.begin() as session:
                with pytest.raises(GenerationNotReady, match="operation identity required"):
                    await service.publish_generation_in_transaction(
                        session, final, expected_catalog_revision=0, operation_id=None
                    )
            async with factory.begin() as session:
                (await session.get(KnowledgeIngestionJob, job.id)).generation = uuid4()
            with pytest.raises(OperationCheckpointConflict):
                await publish(factory, store, job, final)
            async with factory.begin() as session:
                row = await session.get(KnowledgeIngestionJob, job.id)
                row.generation = job.generation
                row.stage = "canceled"
            with pytest.raises(OperationCheckpointConflict):
                await publish(factory, store, job, final)
            async with factory.begin() as session:
                (await session.get(KnowledgeIngestionJob, job.id)).stage = "normalized"
            with pytest.raises(RuntimeError, match="owner TX failed"):
                async with factory.begin() as session:
                    await service.publish_generation_in_transaction(
                        session, final, expected_catalog_revision=0, operation_id=job.id
                    )
                    (await session.get(KnowledgeIngestionJob, job.id)).stage = "published"
                    raise RuntimeError("owner TX failed")
            async with factory() as session:
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id is None
                assert (await session.get(IndexGeneration, final.generation_id)).state == "ready"
                assert (await session.get(KnowledgeIngestionJob, job.id)).stage == "normalized"
                assert (
                    await load_operation_checkpoint(session, job.id)
                ).checkpoint.publication_receipt is None
            receipt = await publish(factory, store, job, final)
            async with factory() as session:
                assert (await session.get(KnowledgeIngestionJob, job.id)).stage == "published"
                assert (
                    await load_operation_checkpoint(session, job.id)
                ).checkpoint.publication_receipt.catalog_revision == receipt.catalog_revision
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize(
    "invalidation", ["watermark", "scope", "intent_hash", "ordinary_operation", "asset"]
)
def test_explicit_rollback_does_not_relax_watermark_scope_or_intent(
    database, tmp_path, invalidation
):
    from src.modules.knowledge.publication import CatalogConflict, GenerationNotReady

    async def exercise():
        engine, factory, store, _provider, _vectors, coordinator = await fixture(database, tmp_path)
        try:
            job1, can1 = await candidate(factory, store)
            first = await ready(coordinator, job1, can1)
            await publish(factory, store, job1, first)
            job2, can2 = await candidate(factory, store)
            second = await ready(coordinator, job2, can2)
            await publish(factory, store, job2, second)
            operation = await rollback_operation(factory, job1, first, 2)
            async with factory.begin() as session:
                if invalidation == "watermark":
                    (await session.get(KnowledgeGenerationCatalog, 1)).high_water_mark += 1
                elif invalidation == "scope":
                    (await session.get(KnowledgeDocument, job1.document_id)).enabled = False
                elif invalidation == "intent_hash":
                    (await session.get(KnowledgeMutation, operation.id)).command_sha256 = "f" * 64
            if invalidation == "asset":
                ref = first.asset_refs[0]
                path = _filesystem_path(
                    store.version_root(
                        ArtifactIds(ref.knowledge_base_id, ref.document_id, ref.version_id)
                    )
                    / ref.relative_path
                )
                path.chmod(0o600)
                path.write_bytes(b"corrupt retained asset")
            with pytest.raises((CatalogConflict, GenerationNotReady)):
                await PublicationService(factory, store).rollback_generation(
                    first,
                    expected_catalog_revision=2,
                    operation_id=job1.id if invalidation == "ordinary_operation" else operation.id,
                )
            async with factory() as session:
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id == second.generation_id
                assert (
                    await session.get(IndexGeneration, first.generation_id)
                ).state == "superseded"
                assert (
                    await load_operation_checkpoint(session, operation.id)
                ).checkpoint.publication_receipt is None
        finally:
            await engine.dispose()

    run(exercise())


def test_document_coverage_uses_its_own_revision_gaps(database, tmp_path):
    from src.modules.knowledge.models import CanonicalBrowseProjection, GenerationCanonicalRevision
    from src.modules.knowledge.service import KnowledgeService

    async def exercise():
        engine, sessions, store, _, _, coordinator = await fixture(database, tmp_path)
        service = KnowledgeService(sessions, store)
        base_id = uuid4()
        try:
            healthy_job, healthy = await candidate(sessions, store, base=base_id)
            await publish(
                sessions, store, healthy_job, await ready(coordinator, healthy_job, healthy)
            )
            partial_job, partial = await candidate(sessions, store, base=base_id)
            final = await ready(coordinator, partial_job, partial)
            await publish(sessions, store, partial_job, final)
            await service.list_documents(base_id)
            # Use a synthetic catalog receipt matching a mixed-coverage generation.
            # The generic binary fixture itself has no page rendering for either document.
            gaps = tuple(gap for gap in final.coverage_gaps if gap.startswith(f"{partial.id}:"))
            assert gaps
            mixed = final.model_copy(update={"generation_id": uuid4(), "coverage_gaps": gaps})
            async with sessions.begin() as session:
                generation = IndexGeneration(
                    id=mixed.generation_id,
                    manifest_json=mixed.model_dump(mode="json"),
                    manifest_sha256=mixed.sha256,
                    state="building",
                )
                session.add(generation)
                await session.flush()
                for canonical in (healthy, partial):
                    session.add(
                        GenerationCanonicalRevision(
                            generation_id=mixed.generation_id,
                            canonical_revision_id=canonical.id,
                            source_revision_id=canonical.source_revision_id,
                            document_id=canonical.document_id,
                        )
                    )
                    projection = await session.get(CanonicalBrowseProjection, canonical.id)
                    projection.payload = {**projection.payload, "inventory_status": "verified"}
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                generation.state = "published"
                catalog.current_generation_id = mixed.generation_id
            docs = {doc.id: doc.index_coverage for doc in await service.list_documents(base_id)}
            assert docs == {healthy.document_id: "complete", partial.document_id: "partial"}
        finally:
            await engine.dispose()

    run(exercise())
