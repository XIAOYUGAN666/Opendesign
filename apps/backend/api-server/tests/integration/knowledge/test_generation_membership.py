from dataclasses import replace
from uuid import UUID, uuid4

import pytest

from src.modules.knowledge.crud import current_canonical
from src.modules.knowledge.generation import GenerationConflict
from src.modules.knowledge.ingestion.checkpoints import (
    OperationCheckpointConflict,
    load_operation_checkpoint,
)
from src.modules.knowledge.management import command_hash
from src.modules.knowledge.models import (
    KnowledgeDeletionJob,
    KnowledgeDocument,
    KnowledgeGenerationCatalog,
    KnowledgeMutation,
)
from src.modules.knowledge.publication import (
    CatalogConflict,
    GenerationNotReady,
    PublicationService,
)
from tests.integration.knowledge.test_generation_coordinator import (
    candidate,
    fixture,
    publish,
    ready,
    rollback_operation,
    run,
)
from tests.integration.knowledge.test_generation_coordinator import (
    database as _database,
)

database = _database


class SimulatedProcessExit(BaseException):
    """Exercise a process exit before the pipeline can journal a failure."""


async def visibility(factory, owner, enabled):
    async with factory.begin() as session:
        catalog = await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
        document = await session.get(KnowledgeDocument, owner.document_id, with_for_update=True)
        before = document.revision
        changed = document.enabled != enabled
        if changed:
            document.enabled = enabled
            document.revision += 1
            catalog.high_water_mark += 1
        command = {"scope": "document_patch", "expected_revision": before, "enabled": enabled}
        operation = KnowledgeMutation(
            id=uuid4(),
            knowledge_base_id=owner.knowledge_base_id,
            document_id=owner.document_id,
            idempotency_key=uuid4(),
            command_json=command,
            command_sha256=command_hash(command),
            expected_revisions_json={},
            state="queued",
            result_json={
                "membership": {
                    "ready": True,
                    "high_water_mark": catalog.high_water_mark,
                    "document_revisions": {str(document.id): document.revision},
                },
                "items": [
                    {"target_id": str(document.id), "state": "applied" if changed else "skipped"}
                ],
            },
        )
        session.add(operation)
        return operation


async def membership(coordinator, factory, store, operation, profile):
    pending = await coordinator.prepare_membership(operation_id=operation.id, profile=profile)
    coverage = await coordinator.index(operation_id=operation.id, manifest=pending)
    final = await coordinator.mark_ready(
        operation_id=operation.id, manifest=pending, coverage=coverage
    )
    async with factory.begin() as session:
        reservation = (
            await load_operation_checkpoint(session, operation.id)
        ).checkpoint.generation_reservation
        await PublicationService(factory, store).publish_generation_in_transaction(
            session,
            final,
            expected_catalog_revision=reservation.expected_catalog_revision,
            operation_id=operation.id,
        )
        (await session.get(KnowledgeMutation, operation.id)).state = "applied"
    return final


def test_disabled_a_edit_b_and_edit_disabled_a_then_reenable_latest_head(database, tmp_path):
    async def exercise():
        engine, factory, store, _provider, vectors, coordinator = await fixture(database, tmp_path)
        try:
            ja, ca = await candidate(factory, store)
            first = await ready(coordinator, ja, ca)
            await publish(factory, store, ja, first)
            disabled = await visibility(factory, ja, False)
            exclusion = await membership(coordinator, factory, store, disabled, first.profile)
            assert (
                exclusion.indexed_canonical_revision_ids == () and exclusion.coverage == "complete"
            )
            assert exclusion.generation_id not in vectors.points and vectors.upserts == 1
            assert not any(
                a.relative_path.startswith("representations/") for a in exclusion.asset_refs
            )
            jb, cb = await candidate(factory, store)
            combined = await ready(coordinator, jb, cb)
            assert {m.canonical_revision_id for m in combined.member_visibility} == {ca.id, cb.id}
            assert combined.indexed_canonical_revision_ids == (cb.id,)
            await publish(factory, store, jb, combined)
            edit, newer = await candidate(
                factory,
                store,
                base=ja.knowledge_base_id,
                document=ca.document_id,
                parent=ca.id,
                text="disabled edited head",
            )
            edited = await ready(coordinator, edit, newer)
            assert newer.id not in edited.indexed_canonical_revision_ids
            await publish(factory, store, edit, edited)
            async with factory() as session:
                assert (await current_canonical(session, ca.document_id)).id == newer.id
            enable = await visibility(factory, ja, True)
            enabled = await membership(coordinator, factory, store, enable, first.profile)
            assert set(enabled.indexed_canonical_revision_ids) == {newer.id, cb.id}
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("state", ["failed", "active", "processing"])
def test_attempt_state_transition_preserves_previously_valid_indexed_head(
    database, tmp_path, state
):
    async def exercise():
        engine, factory, store, _provider, _vectors, coordinator = await fixture(database, tmp_path)
        try:
            ja, ca = await candidate(factory, store)
            first = await ready(coordinator, ja, ca)
            await publish(factory, store, ja, first)
            jb, cb = await candidate(factory, store)
            pending = await coordinator.prepare(
                operation_id=jb.id,
                source_revision_id=cb.source_revision_id,
                canonical_revision_id=cb.id,
                profile=first.profile,
            )
            async with factory.begin() as session:
                (await session.get(KnowledgeDocument, ca.document_id)).state = state
                (await session.get(KnowledgeDocument, cb.document_id)).state = "active"
            coverage = await coordinator.index(operation_id=jb.id, manifest=pending)
            final = await coordinator.mark_ready(
                operation_id=jb.id, manifest=pending, coverage=coverage
            )
            await publish(factory, store, jb, final)
            assert set(final.indexed_canonical_revision_ids) == {ca.id, cb.id}
        finally:
            await engine.dispose()

    run(exercise())


def test_unrelated_visibility_allows_staging_then_refreezes_before_publication(database, tmp_path):
    async def exercise():
        engine, factory, store, provider, _vectors, coordinator = await fixture(database, tmp_path)
        try:
            ja, ca = await candidate(factory, store)
            first = await ready(coordinator, ja, ca)
            await publish(factory, store, ja, first)
            jb, cb = await candidate(factory, store)
            pending = await coordinator.prepare(
                operation_id=jb.id,
                source_revision_id=cb.source_revision_id,
                canonical_revision_id=cb.id,
                profile=first.profile,
            )
            await visibility(factory, ja, False)
            calls = provider.calls
            coverage = await coordinator.index(operation_id=jb.id, manifest=pending)
            assert provider.calls == calls + 1
            with pytest.raises(GenerationConflict):
                await coordinator.mark_ready(
                    operation_id=jb.id, manifest=pending, coverage=coverage
                )
            refreshed = await ready(coordinator, jb, cb)
            assert (
                refreshed.generation_id != pending.generation_id
                and refreshed.indexed_canonical_revision_ids == (cb.id,)
            )
            assert provider.calls == calls + 1
        finally:
            await engine.dispose()

    run(exercise())


def test_representation_stage_records_and_reuses_actual_work_before_index(
    database, tmp_path, monkeypatch
):
    async def exercise():
        engine, factory, store, provider, vectors, coordinator = await fixture(database, tmp_path)
        try:
            job, canonical = await candidate(factory, store)
            from src.modules.knowledge.retrieval.profile import RepresentationProfile

            pending = await coordinator.prepare(
                operation_id=job.id,
                source_revision_id=canonical.source_revision_id,
                canonical_revision_id=canonical.id,
                profile=RepresentationProfile(version="test", chunking_version="test"),
            )
            build = coordinator.builder.build
            builds = []

            async def record(*args):
                builds.append(args[0].id)
                return await build(*args)

            monkeypatch.setattr(coordinator.builder, "build", record)
            batches = {}
            upsert = vectors.upsert_representations

            async def capture(manifest, embeddings, *, generation_id):
                batches[generation_id, manifest.sha256] = replace(embeddings, observations=())
                return await upsert(manifest, embeddings, generation_id=generation_id)

            async def reuse(manifest, *, generation_id):
                return batches.get((generation_id, manifest.sha256))

            monkeypatch.setattr(vectors, "upsert_representations", capture)
            monkeypatch.setattr(vectors, "read_reusable_embeddings", reuse)
            refs = await coordinator.prepare_representations(operation_id=job.id, manifest=pending)
            assert len(refs) == 1 and builds == [canonical.id] and provider.calls == 0
            async with factory() as session:
                reservation = (
                    await load_operation_checkpoint(session, job.id)
                ).checkpoint.generation_reservation
                assert (
                    reservation.representations_prepared
                    and reservation.representation_manifests == refs
                )
            assert (
                await coordinator.prepare_representations(operation_id=job.id, manifest=pending)
                == refs
            )
            coverage = await coordinator.index(operation_id=job.id, manifest=pending)
            final = await coordinator.mark_ready(
                operation_id=job.id, manifest=pending, coverage=coverage
            )
            assert builds == [canonical.id] and provider.calls == 1
            await publish(factory, store, job, final)

            next_job, next_canonical = await candidate(factory, store)
            next_pending = await coordinator.prepare(
                operation_id=next_job.id,
                source_revision_id=next_canonical.source_revision_id,
                canonical_revision_id=next_canonical.id,
                profile=final.profile,
            )
            next_refs = await coordinator.prepare_representations(
                operation_id=next_job.id, manifest=next_pending
            )
            assert {ref.version_id for ref in next_refs} == {next_canonical.id}
            assert builds == [canonical.id, next_canonical.id] and provider.calls == 1
            next_coverage = await coordinator.index(operation_id=next_job.id, manifest=next_pending)
            assert len(next_coverage) == 1 and provider.calls == 2
        finally:
            await engine.dispose()

    run(exercise())


def test_membership_rejects_unacknowledged_metadata_and_unlinked_deletion_gate(database, tmp_path):
    async def exercise():
        engine, factory, store, provider, _vectors, coordinator = await fixture(database, tmp_path)
        try:
            owner, canonical = await candidate(factory, store)
            first = await ready(coordinator, owner, canonical)
            await publish(factory, store, owner, first)
            operation = await visibility(factory, owner, False)
            async with factory() as session:
                row = await session.get(KnowledgeMutation, operation.id)
                original_result, original_hash = row.result_json, row.command_sha256
            for invalid in ("ready", "revision", "hash"):
                async with factory.begin() as session:
                    row = await session.get(KnowledgeMutation, operation.id)
                    if invalid == "hash":
                        row.command_sha256 = "f" * 64
                    else:
                        proof = {**original_result["membership"]}
                        if invalid == "ready":
                            proof["ready"] = False
                        else:
                            proof["document_revisions"] = {str(owner.document_id): 999}
                        row.result_json = {**original_result, "membership": proof}
                with pytest.raises(GenerationConflict):
                    await coordinator.prepare_membership(
                        operation_id=operation.id, profile=first.profile
                    )
                async with factory.begin() as session:
                    row = await session.get(KnowledgeMutation, operation.id)
                    assert (
                        await load_operation_checkpoint(session, operation.id)
                    ).checkpoint.generation_reservation is None
                    row.result_json, row.command_sha256 = original_result, original_hash
            # The same admitted successful target can use authoritative batch syntax.
            async with factory.begin() as session:
                row = await session.get(KnowledgeMutation, operation.id)
                command = {
                    "scope": "document_batch",
                    "action": "disable",
                    "targets": [{"document_id": str(owner.document_id), "expected_revision": 1}],
                }
                row.command_json, row.command_sha256 = command, command_hash(command)
            await coordinator.prepare_membership(operation_id=operation.id, profile=first.profile)
            prune = await removal(factory, owner)
            async with factory.begin() as session:
                deletion = await session.get(
                    KnowledgeDeletionJob,
                    UUID(prune.command_json["deletion_job_id"]),
                )
                deletion.writes_blocked = False
            calls = provider.calls
            with pytest.raises(GenerationConflict):
                await coordinator.prepare_membership(operation_id=prune.id, profile=first.profile)
            assert provider.calls == calls
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("change", ["watermark", "tamper", "profile"])
def test_refreeze_reuses_committed_partition_for_same_profile(database, tmp_path, change):
    async def exercise():
        engine, factory, store, provider, vectors, coordinator = await fixture(database, tmp_path)
        try:
            owner, canonical = await candidate(factory, store)
            first = await ready(coordinator, owner, canonical)
            async with factory() as session:
                old = (
                    await load_operation_checkpoint(session, owner.id)
                ).checkpoint.generation_reservation
            if change == "tamper":
                from src.modules.knowledge.artifacts.store import _filesystem_path

                record = old.partitions[0].attempts[-1].cache_record
                cache_file = _filesystem_path(
                    store.root
                    / "staging"
                    / str(owner.id)
                    / "embedding-batches"
                    / f"{record.batch_name}.json"
                )
                cache_file.write_bytes(cache_file.read_bytes().replace(b"0.1", b"0.2", 1))
            async with factory.begin() as session:
                (await session.get(KnowledgeGenerationCatalog, 1)).high_water_mark += 1
            profile = (
                first.profile.model_copy(update={"version": "changed-profile"})
                if change == "profile"
                else first.profile
            )
            pending = await coordinator.prepare(
                operation_id=owner.id,
                source_revision_id=canonical.source_revision_id,
                canonical_revision_id=canonical.id,
                profile=profile,
            )
            assert pending.generation_id != first.generation_id
            calls, upserts = provider.calls, vectors.upserts
            coverage = await coordinator.index(operation_id=owner.id, manifest=pending)
            final = await coordinator.mark_ready(
                operation_id=owner.id, manifest=pending, coverage=coverage
            )
            assert provider.calls == calls + (change == "profile")
            assert vectors.upserts == upserts + (change == "profile")
            assert vectors.points[first.generation_id]
            if change == "profile":
                assert vectors.points[final.generation_id]
            else:
                assert not vectors.points.get(final.generation_id)
            async with factory() as session:
                new = (
                    await load_operation_checkpoint(session, owner.id)
                ).checkpoint.generation_reservation
                if change in {"watermark", "tamper"}:
                    assert (
                        new.partitions[0].attempts[-1].cache_record
                        == old.partitions[0].attempts[-1].cache_record
                    )
                assert new.partitions[0].coverage.generation_id == final.generation_id
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("outcome", ["conflict", "failed"])
def test_admitted_disabled_flag_survives_reconciliation_terminal_outcome(
    database, tmp_path, outcome
):
    async def exercise():
        engine, factory, store, _provider, vectors, coordinator = await fixture(database, tmp_path)
        try:
            owner_a, canonical_a = await candidate(factory, store)
            first = await ready(coordinator, owner_a, canonical_a)
            await publish(factory, store, owner_a, first)
            owner_b, canonical_b = await candidate(factory, store)
            second = await ready(coordinator, owner_b, canonical_b)
            await publish(factory, store, owner_b, second)
            operation = await visibility(factory, owner_a, False)
            if outcome == "conflict":
                async with factory.begin() as session:
                    document = await session.get(KnowledgeDocument, owner_a.document_id)
                    document.display_name = "renamed after disable admission"
                    document.revision += 1
                # Actual reconciliation remains exact-revision guarded.
                with pytest.raises(GenerationConflict, match="revision mismatch"):
                    await coordinator.prepare_membership(
                        operation_id=operation.id, profile=first.profile
                    )
            else:
                pending = await coordinator.prepare_membership(
                    operation_id=operation.id, profile=first.profile
                )
                upserts = vectors.upserts
                coverage = await coordinator.index(operation_id=operation.id, manifest=pending)
                assert vectors.upserts == upserts
                async with factory.begin() as session:
                    (await session.get(KnowledgeGenerationCatalog, 1)).high_water_mark += 1
                with pytest.raises(GenerationConflict):
                    await coordinator.mark_ready(
                        operation_id=operation.id, manifest=pending, coverage=coverage
                    )
            async with factory.begin() as session:
                (await session.get(KnowledgeMutation, operation.id)).state = outcome
            with pytest.raises(OperationCheckpointConflict):
                await coordinator.prepare_membership(
                    operation_id=operation.id, profile=first.profile
                )
            edit_b, next_b = await candidate(
                factory,
                store,
                base=owner_b.knowledge_base_id,
                document=owner_b.document_id,
                parent=canonical_b.id,
                text="unrelated B update",
            )
            final = await ready(coordinator, edit_b, next_b)
            await publish(factory, store, edit_b, final)
            assert final.indexed_canonical_revision_ids == (next_b.id,)
            assert (
                next(
                    m for m in final.member_visibility if m.document_id == owner_a.document_id
                ).visibility_operation_id
                == operation.id
            )
            async with factory() as session:
                row = await session.get(KnowledgeMutation, operation.id)
                assert row.state == outcome and row.result_json["membership"]["ready"]
                assert (await current_canonical(session, owner_a.document_id)).id == canonical_a.id
        finally:
            await engine.dispose()

    run(exercise())


def test_actual_hwm_change_after_text_prevents_visual_and_upsert(database, tmp_path, monkeypatch):
    from src.modules.knowledge.crud import operation_claim
    from src.modules.knowledge.models import KnowledgeIngestionJob
    from tests.integration.knowledge.test_actual_ingestion import accept, setup

    async def exercise():
        parts = await setup(database, tmp_path)
        engine, factory, _, _, _, _, provider, vectors, service, runner, pipeline = parts
        try:
            operation_id = await accept(factory, service, tmp_path)
            advance = runner.advance

            async def prepare_only(job):
                if job.stage == "chunked":
                    raise SimulatedProcessExit("prepared stage boundary")
                await advance(job)

            monkeypatch.setattr(runner, "advance", prepare_only)
            with pytest.raises(SimulatedProcessExit, match="prepared stage boundary"):
                await pipeline.run(operation_id)
            text = provider.embed_text

            async def invalidate_after_text(*args, **kwargs):
                result = await text(*args, **kwargs)
                async with factory.begin() as session:
                    (await session.get(KnowledgeGenerationCatalog, 1)).high_water_mark += 1
                    document = await session.get(KnowledgeDocument, job.document_id)
                    document.enabled = False
                    document.revision += 1
                return result

            monkeypatch.setattr(provider, "embed_text", invalidate_after_text)
            async with factory() as session:
                job = await session.get(KnowledgeIngestionJob, operation_id)
            async with operation_claim(factory, operation_id) as acquired:
                assert acquired
                pending = await runner.coordinator.prepare(
                    operation_id=operation_id,
                    source_revision_id=job.source_revision_id,
                    canonical_revision_id=job.candidate_canonical_id,
                    profile=runner.profile,
                )
                with pytest.raises(GenerationConflict):
                    await runner.coordinator.index(operation_id=operation_id, manifest=pending)
            assert provider.calls == 1 and vectors.upserts == 0
            async with factory() as session:
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id is None
                assert (await session.get(KnowledgeIngestionJob, operation_id)).stage != "published"
                assert (
                    await load_operation_checkpoint(session, operation_id)
                ).checkpoint.publication_receipt is None
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("invalidation", ["cancel", "attempt", "hwm"])
@pytest.mark.parametrize("next_effect", ["text", "visual"])
def test_late_request_guard_invalidation_prevents_next_effect(
    database, tmp_path, monkeypatch, invalidation, next_effect
):
    from sqlalchemy.ext.asyncio import AsyncSession

    from src.modules.knowledge.crud import operation_claim
    from src.modules.knowledge.models import KnowledgeBase, KnowledgeIngestionJob
    from tests.integration.knowledge.test_actual_ingestion import accept, setup

    async def exercise():
        parts = await setup(database, tmp_path)
        engine, factory, _, _, _, _, provider, vectors, service, runner, pipeline = parts
        try:
            operation_id = await accept(factory, service, tmp_path)
            advance = runner.advance

            async def prepare_only(job):
                if job.stage == "chunked":
                    raise SimulatedProcessExit("prepared stage boundary")
                await advance(job)

            monkeypatch.setattr(runner, "advance", prepare_only)
            with pytest.raises(SimulatedProcessExit, match="prepared stage boundary"):
                await pipeline.run(operation_id)
            async with factory() as session:
                job = await session.get(KnowledgeIngestionJob, operation_id)
            armed = False
            observed = []
            get = AsyncSession.get

            async def pause_scope_query(session, entity, ident, **kwargs):
                nonlocal armed
                result = await get(session, entity, ident, **kwargs)
                if armed and entity is KnowledgeBase:
                    armed = False
                    # The scope SELECT has completed after the attempt and catalog checks.
                    observed.append(result)
                    async with factory.begin() as writer:
                        if invalidation == "hwm":
                            (await get(writer, KnowledgeGenerationCatalog, 1)).high_water_mark += 1
                            document = await get(writer, KnowledgeDocument, job.document_id)
                            document.enabled = False
                            document.revision += 1
                        else:
                            current = await get(writer, KnowledgeIngestionJob, operation_id)
                            if invalidation == "cancel":
                                current.stage = "cancel_requested"
                            else:
                                current.generation = uuid4()
                return result

            embed = runner.coordinator.embedding.embed
            text = provider.embed_text

            async def arm_text(*args, **kwargs):
                nonlocal armed
                armed = next_effect == "text"
                return await embed(*args, **kwargs)

            async def arm_visual(*args, **kwargs):
                nonlocal armed
                result = await text(*args, **kwargs)
                armed = next_effect == "visual"
                return result

            monkeypatch.setattr(AsyncSession, "get", pause_scope_query)
            monkeypatch.setattr(runner.coordinator.embedding, "embed", arm_text)
            monkeypatch.setattr(provider, "embed_text", arm_visual)
            async with operation_claim(factory, operation_id) as acquired:
                assert acquired
                pending = await runner.coordinator.prepare(
                    operation_id=operation_id,
                    source_revision_id=job.source_revision_id,
                    canonical_revision_id=job.candidate_canonical_id,
                    profile=runner.profile,
                )
                with pytest.raises(OperationCheckpointConflict):
                    await runner.coordinator.index(operation_id=operation_id, manifest=pending)
            assert observed and not armed
            assert provider.calls == (0 if next_effect == "text" else 1)
            assert vectors.upserts == 0
            async with factory() as session:
                assert (
                    await load_operation_checkpoint(session, operation_id)
                ).checkpoint.publication_receipt is None
                assert (
                    await session.get(KnowledgeGenerationCatalog, 1)
                ).current_generation_id is None
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("metadata", [True, False])
def test_late_request_guard_rename_requires_exact_metadata_revision_only(
    database, tmp_path, monkeypatch, metadata
):
    from sqlalchemy.ext.asyncio import AsyncSession

    from src.modules.knowledge import generation
    from src.modules.knowledge.crud import operation_claim

    async def exercise():
        engine, factory, store, provider, vectors, coordinator = await fixture(database, tmp_path)
        try:
            owner_a, canonical_a = await candidate(factory, store)
            first = await ready(coordinator, owner_a, canonical_a)
            await publish(factory, store, owner_a, first)
            owner_b, canonical_b = await candidate(factory, store)
            combined = await ready(coordinator, owner_b, canonical_b)
            await publish(factory, store, owner_b, combined)
            if metadata:
                operation = await visibility(factory, owner_a, False)
                pending = await coordinator.prepare_membership(
                    operation_id=operation.id, profile=first.profile
                )
            else:
                operation, canonical = await candidate(
                    factory,
                    store,
                    base=owner_a.knowledge_base_id,
                    document=owner_a.document_id,
                    parent=canonical_a.id,
                    text="new A content",
                )
                pending = await coordinator.prepare(
                    operation_id=operation.id,
                    source_revision_id=canonical.source_revision_id,
                    canonical_revision_id=canonical.id,
                    profile=first.profile,
                )
            await coordinator.prepare_representations(operation_id=operation.id, manifest=pending)
            baseline_calls, baseline_upserts = provider.calls, vectors.upserts
            armed = False
            validating_metadata = False
            observed = []
            get = AsyncSession.get
            validate = generation.validate_membership_operation

            async def during_metadata(*args, **kwargs):
                nonlocal validating_metadata
                validating_metadata = True
                try:
                    return await validate(*args, **kwargs)
                finally:
                    validating_metadata = False

            async def pause_scope_query(session, entity, ident, **kwargs):
                nonlocal armed
                pausing = (
                    armed
                    and entity is KnowledgeDocument
                    and ident == owner_a.document_id
                    and (validating_metadata or not metadata)
                )
                if pausing:
                    kwargs["populate_existing"] = True
                result = await get(session, entity, ident, **kwargs)
                if pausing:
                    armed = False
                    # Keep the actual old ORM object alive to exercise identity-map reuse.
                    observed.append(result)
                    async with factory.begin() as writer:
                        document = await get(writer, KnowledgeDocument, owner_a.document_id)
                        document.display_name = "renamed during request authorization"
                        document.revision += 1
                return result

            embed = coordinator.embedding.embed

            async def arm_request(*args, **kwargs):
                nonlocal armed
                armed = True
                return await embed(*args, **kwargs)

            monkeypatch.setattr(AsyncSession, "get", pause_scope_query)
            monkeypatch.setattr(generation, "validate_membership_operation", during_metadata)
            monkeypatch.setattr(coordinator.embedding, "embed", arm_request)
            async with operation_claim(factory, operation.id) as acquired:
                assert acquired
                if metadata:
                    armed = True
                    with pytest.raises(GenerationConflict):
                        await coordinator.index(operation_id=operation.id, manifest=pending)
                    assert provider.calls == baseline_calls
                    assert vectors.upserts == baseline_upserts
                else:
                    await coordinator.index(operation_id=operation.id, manifest=pending)
                    assert provider.calls > baseline_calls
                    assert vectors.upserts > baseline_upserts
            assert observed and not armed
            async with factory() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                assert catalog.high_water_mark == pending.high_water_mark
                assert catalog.current_generation_id == combined.generation_id
                assert (
                    await load_operation_checkpoint(session, operation.id)
                ).checkpoint.publication_receipt is None
        finally:
            await engine.dispose()

    run(exercise())


async def removal(factory, owner):
    async with factory.begin() as session:
        catalog = await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
        document = await session.get(KnowledgeDocument, owner.document_id, with_for_update=True)
        catalog.high_water_mark += 1
        document.revision += 1
        document.state = "deleting"
        deletion_id, operation_id = uuid4(), uuid4()
        command = {
            "scope": "catalog_remove",
            "deletion_job_id": str(deletion_id),
            "document_ids": [str(document.id)],
        }
        operation = KnowledgeMutation(
            id=operation_id,
            knowledge_base_id=owner.knowledge_base_id,
            document_id=document.id,
            idempotency_key=uuid4(),
            command_json=command,
            command_sha256=command_hash(command),
            expected_revisions_json={},
            state="queued",
            result_json={
                "membership": {
                    "ready": True,
                    "high_water_mark": catalog.high_water_mark,
                    "document_revisions": {str(document.id): document.revision},
                }
            },
        )
        deletion = KnowledgeDeletionJob(
            id=deletion_id,
            knowledge_base_id=owner.knowledge_base_id,
            document_id=document.id,
            target_kind="document",
            state="deleting",
            writes_blocked=True,
            checkpoint_json={
                "catalogMutationId": str(operation_id),
                "targetDocumentIds": [str(document.id)],
                "highWaterMark": catalog.high_water_mark,
            },
        )
        session.add_all([operation, deletion])
        return operation


@pytest.mark.parametrize("keep_other", [False, True])
def test_explicit_journal_prune_preserves_other_heads_or_acknowledges_empty_scope(
    database, tmp_path, keep_other
):
    async def exercise():
        engine, factory, store, _provider, vectors, coordinator = await fixture(database, tmp_path)
        try:
            ja, ca = await candidate(factory, store)
            first = await ready(coordinator, ja, ca)
            await publish(factory, store, ja, first)
            if keep_other:
                jb, cb = await candidate(factory, store)
                second = await ready(coordinator, jb, cb)
                await publish(factory, store, jb, second)
            operation = await removal(factory, ja)
            final = await membership(coordinator, factory, store, operation, first.profile)
            assert final.membership_operation_id == operation.id
            assert {x.canonical_revision_id for x in final.canonical_revisions} == (
                {cb.id} if keep_other else set()
            )
            assert final.generation_id not in vectors.points
            assert vectors.upserts == 1 + keep_other
            if not keep_other:
                assert final.coverage == "complete" and not final.asset_refs
            async with factory() as session:
                assert await current_canonical(session, ca.document_id) is None
        finally:
            await engine.dispose()

    run(exercise())


def test_rollback_with_disabled_member_accepts_same_visibility_but_refuses_deletion(
    database, tmp_path
):
    async def exercise():
        engine, factory, store, _provider, _vectors, coordinator = await fixture(database, tmp_path)
        try:
            ja, ca = await candidate(factory, store)
            first = await ready(coordinator, ja, ca)
            await publish(factory, store, ja, first)
            disabled = await visibility(factory, ja, False)
            excluded = await membership(coordinator, factory, store, disabled, first.profile)
            jb, cb = await candidate(factory, store)
            newer = await ready(coordinator, jb, cb)
            await publish(factory, store, jb, newer)
            operation = await rollback_operation(factory, ja, excluded, 3)
            async with factory.begin() as session:
                (await session.get(KnowledgeDocument, ja.document_id)).state = "failed"
            receipt = await PublicationService(factory, store).rollback_generation(
                excluded, expected_catalog_revision=3, operation_id=operation.id
            )
            assert receipt.catalog_revision == 4
            await removal(factory, ja)
            forbidden = await rollback_operation(factory, ja, newer, 4)
            with pytest.raises((CatalogConflict, GenerationNotReady)):
                await PublicationService(factory, store).rollback_generation(
                    newer, expected_catalog_revision=4, operation_id=forbidden.id
                )
        finally:
            await engine.dispose()

    run(exercise())
