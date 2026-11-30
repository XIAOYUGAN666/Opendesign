"""Journaled catalog removal and exact cross-storage deletion in the API owner."""

from __future__ import annotations

import asyncio
import math
from datetime import UTC, datetime
from pathlib import PurePosixPath
from typing import Any
from uuid import UUID, uuid4, uuid5

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore, ArtifactStoreError
from src.modules.knowledge.composition import VectorStorePort
from src.modules.knowledge.crud import operation_claim
from src.modules.knowledge.enums import (
    DeletionState,
    DeletionTargetKind,
    DocumentState,
    IngestionStage,
    KnowledgeBaseState,
    KnowledgeErrorCategory,
)
from src.modules.knowledge.exceptions import (
    KnowledgeBaseNotFound,
    KnowledgeDocumentNotFound,
    KnowledgeRevisionConflict,
)
from src.modules.knowledge.generation import (
    CatalogRemovalIntent,
    GenerationConflict,
    GenerationCoordinator,
    MembershipAdmission,
)
from src.modules.knowledge.indexing.publication_events import record_compilation_change
from src.modules.knowledge.ingestion.checkpoints import (
    GenerationReservation,
    load_operation_checkpoint,
    relevant_generation_reservations,
    write_operation_checkpoint,
)
from src.modules.knowledge.management import command_hash, mutation_command_reference
from src.modules.knowledge.models import (
    CanonicalRevision,
    GenerationCanonicalRevision,
    IndexGeneration,
    KnowledgeBase,
    KnowledgeCitationRetention,
    KnowledgeDeletionJob,
    KnowledgeDocument,
    KnowledgeGenerationCatalog,
    KnowledgeIndexProjection,
    KnowledgeIngestionJob,
    KnowledgeMutation,
    SourceRevision,
)
from src.modules.knowledge.publication import CatalogConflict, PublicationService
from src.modules.knowledge.retrieval.profile import RepresentationProfile
from src.modules.knowledge.schemas import DeletionView

_TERMINAL_INGESTION = {
    "published",
    "duplicate",
    "terminal_failed",
    "canceled",
    "action_required",
    "retryable_failed",
}


class KnowledgeDeletionCoordinator:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        store: ArtifactStore,
        vector_store: VectorStorePort,
        coordinator: GenerationCoordinator,
        publication: PublicationService,
        *,
        profile: RepresentationProfile,
        claim_wait_seconds: float = 10.0,
        claim_poll_interval_seconds: float = 0.05,
    ) -> None:
        if any(
            not math.isfinite(x) or x <= 0
            for x in (claim_wait_seconds, claim_poll_interval_seconds)
        ):
            raise ValueError("deletion claim budgets must be positive and finite")
        self.session_factory, self.store, self.vector_store = session_factory, store, vector_store
        self.coordinator, self.publication, self.profile = (
            coordinator,
            publication,
            profile,
        )
        self.claim_wait_seconds, self.claim_poll_interval_seconds = (
            claim_wait_seconds,
            claim_poll_interval_seconds,
        )

    async def request_document_delete(
        self, knowledge_base_id: UUID, document_id: UUID, *, expected_revision: int | None = None
    ) -> DeletionView:
        job_id = await self._admit(knowledge_base_id, document_id, expected_revision)
        return await self.resume(job_id)

    async def admit_document(self, base_id: UUID, document_id: UUID) -> DeletionView:
        job_id = await self._admit(base_id, document_id, None)
        return self._view(await self._load(job_id))

    async def request_knowledge_base_delete(self, knowledge_base_id: UUID) -> DeletionView:
        return await self.resume(await self._admit(knowledge_base_id, None, None))

    async def _admit(
        self, base_id: UUID, document_id: UUID | None, expected_revision: int | None
    ) -> UUID:
        async with self.session_factory.begin() as session:
            return await self.admit_in_transaction(session, base_id, document_id, expected_revision)

    async def admit_in_transaction(
        self,
        session: AsyncSession,
        base_id: UUID,
        document_id: UUID | None,
        expected_revision: int | None,
    ) -> UUID:
        catalog = await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
        if catalog is None:
            raise ArtifactStoreError("generation catalog unavailable")
        query = select(KnowledgeDeletionJob).where(
            KnowledgeDeletionJob.knowledge_base_id == base_id
        )
        if document_id is None:
            query = query.where(
                KnowledgeDeletionJob.target_kind == DeletionTargetKind.KNOWLEDGE_BASE
            )
        else:
            query = query.where(KnowledgeDeletionJob.document_id == document_id)
        existing = await session.scalar(
            query.order_by(KnowledgeDeletionJob.created_at.desc()).limit(1)
        )
        if existing is not None:
            if document_id is not None and existing.state == DeletionState.DELETE_FAILED:
                existing.state = DeletionState.DELETING
                existing.attempt += 1
                existing.safe_error_category = None
            return existing.id
        base = await session.get(KnowledgeBase, base_id, with_for_update=True)
        if base is None or base.state == KnowledgeBaseState.DELETED:
            raise KnowledgeBaseNotFound()
        if base.state != KnowledgeBaseState.ACTIVE:
            raise KnowledgeRevisionConflict()
        docs_query = select(KnowledgeDocument).where(KnowledgeDocument.knowledge_base_id == base_id)
        if document_id is not None:
            docs_query = docs_query.where(KnowledgeDocument.id == document_id)
        documents = tuple((await session.scalars(docs_query.order_by(KnowledgeDocument.id))).all())
        if document_id is not None and (
            not documents or documents[0].state == DocumentState.DELETED
        ):
            raise KnowledgeDocumentNotFound()
        if expected_revision is not None and documents[0].revision != expected_revision:
            raise KnowledgeRevisionConflict()
        targets = tuple(d.id for d in documents)
        now = datetime.now(UTC)
        await self._cancel_content(session, base_id, targets, now)
        documents = tuple(
            (
                await session.scalars(
                    docs_query.order_by(KnowledgeDocument.id)
                    .with_for_update()
                    .execution_options(populate_existing=True)
                )
            ).all()
        )
        for document in documents:
            # A base delete may encounter an already gated document. Its earlier
            # receipt remains valid; no second document revision is invented.
            if document.state not in {"deleting", "delete_failed", "deleted"}:
                document.revision += 1
            if document.state != "deleted":
                document.state = DocumentState.DELETING
        catalog.high_water_mark += 1
        if document_id is None:
            base.state = KnowledgeBaseState.DELETING
        job = KnowledgeDeletionJob(
            id=uuid4(),
            knowledge_base_id=base_id,
            document_id=document_id,
            target_kind=DeletionTargetKind.DOCUMENT
            if document_id
            else DeletionTargetKind.KNOWLEDGE_BASE,
            state=DeletionState.DELETING,
            attempt=1,
            writes_blocked=True,
            target_version_ids_json=[],
            artifact_roots_json=[],
            checkpoint_json={
                "schemaVersion": 2,
                "targetDocumentIds": [str(d) for d in targets],
                "highWaterMark": catalog.high_water_mark,
            },
            qdrant_deleted=False,
            artifacts_deleted=False,
            metadata_finalized=False,
        )
        session.add(job)
        if self.coordinator.hybrid_index is not None and targets:
            current = tuple(
                (
                    await session.scalars(
                        select(GenerationCanonicalRevision).where(
                            GenerationCanonicalRevision.generation_id
                            == catalog.current_generation_id,
                            GenerationCanonicalRevision.document_id.in_(targets),
                        )
                    )
                ).all()
            )
            for member in current:
                await record_compilation_change(
                    session,
                    job.id,
                    base_id=base_id,
                    document_id=member.document_id,
                    previous=member.canonical_revision_id,
                    current=None,
                )
        has_heads = (
            document_id is None
            and bool(targets)
            and await session.scalar(
                select(GenerationCanonicalRevision.document_id)
                .where(
                    GenerationCanonicalRevision.generation_id == catalog.current_generation_id,
                    GenerationCanonicalRevision.document_id.in_(targets),
                )
                .limit(1)
            )
            is not None
        )
        if has_heads:
            intent = CatalogRemovalIntent(deletion_job_id=job.id, document_ids=targets)
            command = intent.model_dump(mode="json")
            mutation_id = uuid5(job.id, "catalog_remove")
            session.add(
                KnowledgeMutation(
                    id=mutation_id,
                    knowledge_base_id=base_id,
                    document_id=targets[0],
                    idempotency_key=job.id,
                    command_json=command,
                    command_sha256=command_hash(command),
                    candidate_canonical_id=None,
                    expected_revisions_json={},
                    state="queued",
                    result_json={
                        "membership": MembershipAdmission(
                            ready=True,
                            high_water_mark=catalog.high_water_mark,
                            document_revisions={str(d.id): d.revision for d in documents},
                        ).model_dump(mode="json"),
                        "items": [{"target_id": str(d), "state": "applied"} for d in targets],
                    },
                )
            )
            job.checkpoint_json = {**job.checkpoint_json, "catalogMutationId": str(mutation_id)}
        elif document_id is None:
            job.checkpoint_json = {
                **job.checkpoint_json,
                "pruneComplete": True,
                "pruneNotRequired": True,
            }
        await session.flush()
        return job.id

    @staticmethod
    async def _cancel_content(
        session: AsyncSession, base_id: UUID, targets: tuple[UUID, ...], now: datetime
    ) -> None:
        jobs = (
            await session.scalars(
                select(KnowledgeIngestionJob)
                .where(
                    KnowledgeIngestionJob.knowledge_base_id == base_id,
                    KnowledgeIngestionJob.document_id.in_(targets),
                )
                .order_by(KnowledgeIngestionJob.id)
                .with_for_update()
            )
        ).all()
        for item in jobs:
            if item.stage not in _TERMINAL_INGESTION:
                loaded = await load_operation_checkpoint(session, item.id)
                item.stage = IngestionStage.TERMINAL_FAILED
                item.cancel_requested_at = now
                item.safe_error_category = KnowledgeErrorCategory.DELETE_INCOMPLETE
                item.terminal_at = now
                write_operation_checkpoint(
                    item, loaded.checkpoint.model_copy(update={"stage": item.stage})
                )
        mutations = (
            await session.scalars(
                select(KnowledgeMutation)
                .where(
                    KnowledgeMutation.knowledge_base_id == base_id,
                    KnowledgeMutation.document_id.in_(targets),
                    KnowledgeMutation.command_json["scope"].as_string() == "chunk_revision",
                    KnowledgeMutation.state.in_(("queued", "running")),
                )
                .order_by(KnowledgeMutation.id)
                .with_for_update()
            )
        ).all()
        for mutation in mutations:
            mutation.state = "failed"
            mutation.error_category = KnowledgeErrorCategory.DELETE_INCOMPLETE
            result = dict(mutation.result_json or {})
            result["items"] = [
                {**item, "state": "failed", "reason": "delete_incomplete"}
                if item.get("state") == "applied"
                else item
                for item in result.get("items", [])
            ]
            mutation.result_json = result

    async def resume(self, job_id: UUID) -> DeletionView:
        async with operation_claim(
            self.session_factory, uuid5(job_id, "deletion-execution"), wait=True
        ):
            return await self._resume(job_id)

    async def _resume(self, job_id: UUID) -> DeletionView:
        job = await self._load(job_id)
        # Completed historical audit receipts never decode or reopen retired roots.
        if job.state == DeletionState.DELETED:
            return self._view(job)
        try:
            self._require_current_journal(job)
            if job.state == DeletionState.DELETE_FAILED:
                await self._retry(job_id)
            if job.document_id is None:
                await self._prune(job_id)
            deadline = asyncio.get_running_loop().time() + self.claim_wait_seconds
            job = await self._load(job_id)
            if not job.checkpoint_json.get("claimsDrained"):
                while True:
                    before = await self._enumerate(job_id)
                    await self._drain(
                        self._uuid_list(before.checkpoint_json, "operationIds"), deadline
                    )
                    job = await self._enumerate(job_id)
                    if (
                        before.checkpoint_json["operationIds"]
                        == job.checkpoint_json["operationIds"]
                    ):
                        break
                if job.document_id is None:
                    await self._invalidate_generations(job)
                else:
                    await self._mark_checkpoint(job_id, claimsDrained=True)
            if not job.qdrant_deleted:
                if self.coordinator.hybrid_index is not None:
                    await self._remove_hybrid_points(job)
                generations = self._uuid_list(job.checkpoint_json, "generationIds")
                if job.document_id is not None:
                    await self.vector_store.delete_document(
                        job.knowledge_base_id, job.document_id, generation_ids=generations
                    )
                else:
                    await self.vector_store.delete_base(
                        job.knowledge_base_id, generation_ids=generations
                    )
                await self._mark(job_id, qdrant_deleted=True)
            if not job.artifacts_deleted:
                await self._cleanup(job, deadline)
                await self._mark(job_id, artifacts_deleted=True)
            return await self._finalize(job_id)
        except Exception:  # noqa: BLE001 -- external/private details never enter the receipt.
            return await self._fail(job_id)

    async def _remove_hybrid_points(self, job: KnowledgeDeletionJob) -> None:
        stage = self.coordinator.hybrid_index
        if stage is None:
            return
        async with self.session_factory.begin() as session:
            rows = tuple(
                await session.scalars(
                    select(KnowledgeIndexProjection)
                    .join(
                        CanonicalRevision,
                        CanonicalRevision.id == KnowledgeIndexProjection.canonical_revision_id,
                    )
                    .where(
                        CanonicalRevision.document_id.in_(
                            self._uuid_list(job.checkpoint_json, "targetDocumentIds")
                        )
                    )
                    .with_for_update()
                )
            )
            for row in rows:
                row.cleanup_pending = True
            canonical_ids = {row.canonical_revision_id for row in rows}
        for identifier in canonical_ids:
            await stage.cleanup_revision(identifier)
        async with self.session_factory() as session:
            pending = await session.scalar(
                select(KnowledgeIndexProjection.canonical_revision_id)
                .where(KnowledgeIndexProjection.canonical_revision_id.in_(canonical_ids))
                .limit(1)
            )
            if pending is not None:
                raise ArtifactStoreError("projection cleanup did not finish")

    async def _prune(self, job_id: UUID) -> None:
        job = await self._load(job_id)
        if job.checkpoint_json.get("pruneComplete") is True:
            return
        operation_id = UUID(job.checkpoint_json["catalogMutationId"])
        deadline = asyncio.get_running_loop().time() + self.claim_wait_seconds
        while True:
            async with operation_claim(self.session_factory, operation_id) as acquired:
                if acquired:
                    job = await self._load(job_id)
                    if job.checkpoint_json.get("pruneComplete") is True:
                        return
                    for attempt in range(3):
                        try:
                            pending = await self.coordinator.prepare_membership(
                                operation_id=operation_id, profile=self.profile
                            )
                            coverage = await self.coordinator.index(
                                operation_id=operation_id, manifest=pending
                            )
                            ready = await self.coordinator.mark_ready(
                                operation_id=operation_id, manifest=pending, coverage=coverage
                            )
                            async with self.session_factory.begin() as session:
                                loaded = await load_operation_checkpoint(session, operation_id)
                                reservation = loaded.checkpoint.generation_reservation
                                if reservation is None:
                                    raise ArtifactStoreError("prune reservation unavailable")
                                await self.publication.publish_generation_in_transaction(
                                    session,
                                    ready,
                                    expected_catalog_revision=reservation.expected_catalog_revision,
                                    operation_id=operation_id,
                                )
                                operation = await session.get(
                                    KnowledgeMutation, operation_id, with_for_update=True
                                )
                                deletion = await session.get(
                                    KnowledgeDeletionJob, job_id, with_for_update=True
                                )
                                assert operation is not None and deletion is not None
                                operation.state = "applied"
                                deletion.checkpoint_json = {
                                    **deletion.checkpoint_json,
                                    "pruneComplete": True,
                                }
                            return
                        except (GenerationConflict, CatalogConflict):
                            if attempt == 2:
                                raise
                    raise AssertionError("unreachable prune retry")
            await self._pause(deadline)

    async def _enumerate(self, job_id: UUID) -> KnowledgeDeletionJob:
        job = await self._load(job_id)
        targets = set(self._uuid_list(job.checkpoint_json, "targetDocumentIds"))
        roots: set[ArtifactIds] = set()
        operations: set[UUID] = set()
        staging: set[UUID] = set()
        shared_cache: set[UUID] = set()
        generations: set[UUID] = set()
        batches: dict[str, dict[str, Any]] = {}
        batch_owners: dict[tuple[UUID, str], UUID] = {}

        def add_root(ids: ArtifactIds) -> None:
            if ids.knowledge_base_id != job.knowledge_base_id or ids.document_id not in targets:
                raise ArtifactStoreError("deletion root ownership mismatch")
            roots.add(ids)

        def reservation_evidence(owner: UUID, reservation: GenerationReservation) -> None:
            owned = {
                x.canonical_revision_id: x
                for x in reservation.canonical_map
                if x.knowledge_base_id == job.knowledge_base_id
                and x.document_id in targets
                and x.canonical_revision_id not in reservation.inherited_canonical_ids
            }
            if not owned:
                return
            generations.add(reservation.generation_id)
            operations.add(owner)
            for entry in owned.values():
                add_root(
                    ArtifactIds(
                        entry.knowledge_base_id, entry.document_id, entry.canonical_revision_id
                    )
                )
            record = batches.setdefault(str(owner), {"names": [], "records": []})
            for partition in reservation.partitions:
                for attempt in partition.attempts:
                    key = (owner, attempt.batch_name)
                    previous = batch_owners.setdefault(key, partition.canonical_revision_id)
                    if previous != partition.canonical_revision_id:
                        raise ArtifactStoreError("reserved cache has ambiguous document ownership")
                if partition.canonical_revision_id not in owned:
                    if partition.attempts:
                        shared_cache.add(owner)
                    continue
                for attempt in partition.attempts:
                    record["names"].append(attempt.batch_name)
                    if attempt.cache_record is not None:
                        if (
                            attempt.cache_record.operation_id != owner
                            or attempt.cache_record.batch_name != attempt.batch_name
                        ):
                            raise ArtifactStoreError("cache receipt ownership mismatch")
                        record["records"].append(attempt.cache_record.model_dump(mode="json"))

        async with self.session_factory() as session:
            actual_targets = set(
                (
                    await session.scalars(
                        select(KnowledgeDocument.id).where(
                            KnowledgeDocument.knowledge_base_id == job.knowledge_base_id,
                            KnowledgeDocument.id.in_(targets),
                        )
                    )
                ).all()
            )
            if actual_targets != targets or (
                job.document_id is not None and targets != {job.document_id}
            ):
                raise ArtifactStoreError("deletion target ownership mismatch")
            if "catalogMutationId" in job.checkpoint_json:
                prune_id = UUID(job.checkpoint_json["catalogMutationId"])
                prune = await session.get(KnowledgeMutation, prune_id)
                if (
                    prune is None
                    or prune.state != "applied"
                    or command_hash(prune.command_json) != prune.command_sha256
                ):
                    raise ArtifactStoreError("deletion prune receipt unavailable")
                intent = CatalogRemovalIntent.model_validate(prune.command_json)
                if intent.deletion_job_id != job.id or set(intent.document_ids) != targets:
                    raise ArtifactStoreError("deletion prune ownership mismatch")
                # This is the deletion's own completed build, not an independent
                # B writer. Its complete staging namespace can now be removed.
                operations.add(prune_id)
                staging.add(prune_id)
            canonicals = (
                await session.scalars(
                    select(CanonicalRevision).where(CanonicalRevision.document_id.in_(targets))
                )
            ).all()
            for canonical in canonicals:
                source = await session.get(SourceRevision, canonical.source_revision_id)
                if source is None or source.knowledge_base_id != job.knowledge_base_id:
                    raise ArtifactStoreError("canonical deletion ownership mismatch")
                add_root(ArtifactIds(source.knowledge_base_id, canonical.document_id, canonical.id))
            generations.update(
                (
                    await session.scalars(
                        select(GenerationCanonicalRevision.generation_id).where(
                            GenerationCanonicalRevision.document_id.in_(targets)
                        )
                    )
                ).all()
            )
            jobs = (
                await session.scalars(
                    select(KnowledgeIngestionJob).where(
                        KnowledgeIngestionJob.knowledge_base_id == job.knowledge_base_id,
                        KnowledgeIngestionJob.document_id.in_(targets),
                    )
                )
            ).all()
            mutations = (
                await session.scalars(
                    select(KnowledgeMutation).where(
                        KnowledgeMutation.knowledge_base_id == job.knowledge_base_id,
                        KnowledgeMutation.document_id.in_(targets),
                        KnowledgeMutation.command_json["scope"]
                        .as_string()
                        .in_(("chunk_revision", "image_intake")),
                    )
                )
            ).all()
            content_operations: list[KnowledgeIngestionJob | KnowledgeMutation] = list(jobs)
            content_operations.extend(mutations)
            for operation in content_operations:
                operations.add(operation.id)
                staging.add(operation.id)
                assert operation.document_id is not None
                if (
                    isinstance(operation, KnowledgeMutation)
                    and operation.command_json.get("scope") == "image_intake"
                ):
                    add_root(
                        ArtifactIds(job.knowledge_base_id, operation.document_id, operation.id)
                    )
                    continue
                if operation.candidate_canonical_id is None:
                    continue  # retired terminal audit identities have no active physical reservation
                loaded = await load_operation_checkpoint(session, operation.id)
                operation_checkpoint = loaded.checkpoint
                for candidate in (
                    operation.candidate_canonical_id,
                    operation_checkpoint.candidate_canonical_id,
                    *operation_checkpoint.candidate_history,
                ):
                    if candidate is not None:
                        add_root(
                            ArtifactIds(job.knowledge_base_id, operation.document_id, candidate)
                        )
                if isinstance(operation, KnowledgeMutation):
                    add_root(mutation_command_reference(operation).ids)
                if operation_checkpoint.command_reference is not None:
                    ref = operation_checkpoint.command_reference
                    add_root(ArtifactIds(ref.knowledge_base_id, ref.document_id, ref.version_id))
            for owner, reservation in await relevant_generation_reservations(
                session,
                job.knowledge_base_id,
                document_id=job.document_id,
            ):
                reservation_evidence(owner, reservation)
        async with self.session_factory.begin() as session:
            current = await session.get(KnowledgeDeletionJob, job_id, with_for_update=True)
            assert current is not None
            if current.state == DeletionState.DELETED:
                return current
            checkpoint = dict(current.checkpoint_json)
            for name, values in (
                ("generationIds", generations),
                ("operationIds", operations),
                ("operationStagingIds", staging),
                ("sharedCacheOperationIds", shared_cache),
            ):
                checkpoint[name] = sorted({*checkpoint.get(name, []), *(str(x) for x in values)})
            saved_batches = dict(checkpoint.get("cacheBatches", {}))
            for raw_owner, value in batches.items():
                old = saved_batches.get(raw_owner, {"names": [], "records": []})
                records = {
                    (r["operation_id"], r["batch_name"], r["content_sha256"]): r
                    for r in (*old["records"], *value["records"])
                }
                saved_batches[raw_owner] = {
                    "names": sorted(set(old["names"]) | set(value["names"])),
                    "records": list(records.values()),
                }
            checkpoint["cacheBatches"] = saved_batches
            checkpoint["enumerationComplete"] = True
            current.checkpoint_json = checkpoint
            current.artifact_roots_json = sorted(
                {
                    *current.artifact_roots_json,
                    *(
                        f"artifacts/{x.knowledge_base_id}/{x.document_id}/{x.version_id}"
                        for x in roots
                    ),
                }
            )
            current.target_version_ids_json = sorted(
                {*current.target_version_ids_json, *(str(x.version_id) for x in roots)}
            )
            await session.flush()
            return current

    async def _drain(self, operations: tuple[UUID, ...], deadline: float) -> None:
        for operation_id in operations:
            while True:
                async with operation_claim(self.session_factory, operation_id) as acquired:
                    if acquired:
                        break
                await self._pause(deadline)

    async def _pause(self, deadline: float) -> None:
        remaining = deadline - asyncio.get_running_loop().time()
        if remaining <= 0:
            raise TimeoutError("deletion owner remains active")
        await asyncio.sleep(min(remaining, self.claim_poll_interval_seconds))

    async def _invalidate_generations(self, job: KnowledgeDeletionJob) -> None:
        ids = self._uuid_list(job.checkpoint_json, "generationIds")
        async with self.session_factory.begin() as session:
            catalog = await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
            if catalog is None or catalog.current_generation_id in ids:
                raise ArtifactStoreError("prune boundary is incomplete")
            rows = (
                await session.scalars(
                    select(IndexGeneration)
                    .where(IndexGeneration.id.in_(ids))
                    .order_by(IndexGeneration.id)
                    .with_for_update()
                )
            ).all()
            for row in rows:
                row.state = "failed"
            current = await session.get(KnowledgeDeletionJob, job.id, with_for_update=True)
            assert current is not None
            current.checkpoint_json = {
                **current.checkpoint_json,
                "claimsDrained": True,
                "generationsInvalidated": True,
            }

    async def _cleanup(self, job: KnowledgeDeletionJob, deadline: float) -> None:
        batches = job.checkpoint_json.get("cacheBatches", {})
        whole_staging = set(self._uuid_list(job.checkpoint_json, "operationStagingIds"))
        shared_cache = set(job.checkpoint_json.get("sharedCacheOperationIds", ()))
        owners = {*(str(x) for x in whole_staging), *batches}
        for raw_owner in sorted(owners):
            owner = UUID(raw_owner)
            value = batches.get(raw_owner, {"records": [], "names": []})
            while True:
                async with operation_claim(self.session_factory, owner) as acquired:
                    if acquired:
                        # Erasure is authorized by durable partition ownership.
                        # Recorded cache bytes need not remain valid for reuse.
                        await asyncio.to_thread(
                            self.store.delete_reserved_embedding_batches,
                            owner,
                            tuple(value["names"]),
                        )
                        if owner in whole_staging:
                            if raw_owner in shared_cache:
                                await asyncio.to_thread(
                                    self.store.discard_job_staging,
                                    owner,
                                    preserve_embedding_batches=True,
                                )
                                await asyncio.to_thread(
                                    self.store.require_job_staging_absent,
                                    owner,
                                    preserve_embedding_batches=True,
                                )
                            else:
                                await asyncio.to_thread(self.store.discard_job_staging, owner)
                                await asyncio.to_thread(
                                    self.store.require_job_staging_absent, owner
                                )
                        break
                await self._pause(deadline)
        # Serialize only the filesystem slice of duplicate resumptions. Never
        # hold this claim while waiting for another owner or issuing SQL writes.
        while True:
            async with operation_claim(self.session_factory, job.id) as acquired:
                if acquired:
                    roots = self._artifact_roots(job)
                    async with self.session_factory() as session:
                        retained = set(
                            await session.scalars(
                                select(KnowledgeCitationRetention.canonical_revision_id).where(
                                    KnowledgeCitationRetention.canonical_revision_id.in_(
                                        {root.version_id for root in roots}
                                    )
                                )
                            )
                        )
                    for ids in roots:
                        if ids.version_id in retained:
                            continue
                        await asyncio.to_thread(self.store.delete_version_tree, ids)
                        await asyncio.to_thread(self.store.require_version_tree_absent, ids)
                    return
            await self._pause(deadline)

    @staticmethod
    def _uuid_list(checkpoint: dict[str, Any], name: str) -> tuple[UUID, ...]:
        values = checkpoint[name]
        if not isinstance(values, list) or any(not isinstance(x, str) for x in values):
            raise ArtifactStoreError("deletion scope snapshot is invalid")
        result = tuple(UUID(x) for x in values)
        if len(set(result)) != len(result):
            raise ArtifactStoreError("deletion scope snapshot is duplicated")
        return result

    @classmethod
    def _artifact_roots(cls, job: KnowledgeDeletionJob) -> tuple[ArtifactIds, ...]:
        targets = set(cls._uuid_list(job.checkpoint_json, "targetDocumentIds"))
        roots = []
        for value in job.artifact_roots_json:
            parts = PurePosixPath(value).parts
            if len(parts) != 4 or parts[0] != "artifacts":
                raise ArtifactStoreError("invalid journaled artifact root")
            ids = ArtifactIds(UUID(parts[1]), UUID(parts[2]), UUID(parts[3]))
            if (
                ids.knowledge_base_id != job.knowledge_base_id
                or ids.document_id not in targets
                or str(ids.version_id) not in job.target_version_ids_json
            ):
                raise ArtifactStoreError("journaled artifact root escaped deletion scope")
            roots.append(ids)
        if {str(x.version_id) for x in roots} != set(job.target_version_ids_json):
            raise ArtifactStoreError("journaled artifact root snapshot is incomplete")
        return tuple(roots)

    @staticmethod
    def _require_current_journal(job: KnowledgeDeletionJob) -> None:
        if job.checkpoint_json.get("schemaVersion") != 2 or not job.writes_blocked:
            raise ArtifactStoreError("active deletion journal is unavailable")

    async def _load(self, job_id: UUID) -> KnowledgeDeletionJob:
        async with self.session_factory() as session:
            job = await session.get(KnowledgeDeletionJob, job_id)
            if job is None:
                raise KnowledgeDocumentNotFound()
            return job

    async def _mark(self, job_id: UUID, **values: bool) -> None:
        async with self.session_factory.begin() as session:
            job = await session.get(KnowledgeDeletionJob, job_id, with_for_update=True)
            assert job is not None
            if job.state == DeletionState.DELETED:
                return
            for name, value in values.items():
                setattr(job, name, value)

    async def _mark_checkpoint(self, job_id: UUID, **values: bool | list[str]) -> None:
        async with self.session_factory.begin() as session:
            job = await session.get(KnowledgeDeletionJob, job_id, with_for_update=True)
            assert job is not None
            job.checkpoint_json = {**job.checkpoint_json, **values}

    async def _retry(self, job_id: UUID) -> None:
        async with self.session_factory.begin() as session:
            job = await session.get(KnowledgeDeletionJob, job_id, with_for_update=True)
            assert job is not None
            if job.state == DeletionState.DELETE_FAILED:
                job.state = DeletionState.DELETING
                job.attempt += 1
                job.safe_error_category = None

    async def _finalize(self, job_id: UUID) -> DeletionView:
        async with self.session_factory.begin() as session:
            catalog = await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
            job = await session.get(KnowledgeDeletionJob, job_id, with_for_update=True)
            assert job is not None and catalog is not None
            if job.state == DeletionState.DELETED:
                return self._view(job)
            if not (
                job.qdrant_deleted
                and job.artifacts_deleted
                and all(
                    job.checkpoint_json.get(x) is True
                    for x in (
                        "enumerationComplete",
                        "claimsDrained",
                    )
                )
            ):
                raise ArtifactStoreError("deletion journal is incomplete")
            if job.document_id is None and not all(
                job.checkpoint_json.get(key) is True
                for key in ("pruneComplete", "generationsInvalidated")
            ):
                raise ArtifactStoreError("base generation invalidation is incomplete")
            base = await session.get(KnowledgeBase, job.knowledge_base_id, with_for_update=True)
            for target in self._uuid_list(job.checkpoint_json, "targetDocumentIds"):
                document = await session.get(KnowledgeDocument, target, with_for_update=True)
                assert document is not None
                document.state = DocumentState.DELETED
            if job.document_id is None:
                assert base is not None
                base.state = KnowledgeBaseState.DELETED
            job.metadata_finalized, job.state, job.safe_error_category = (
                True,
                DeletionState.DELETED,
                None,
            )
            job.terminal_at = datetime.now(UTC)
            await session.flush()
            await session.refresh(job)
            return self._view(job)

    async def _fail(self, job_id: UUID) -> DeletionView:
        async with self.session_factory.begin() as session:
            await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
            job = await session.get(KnowledgeDeletionJob, job_id, with_for_update=True)
            assert job is not None
            if job.state == DeletionState.DELETED:
                return self._view(job)
            job.state, job.safe_error_category = (
                DeletionState.DELETE_FAILED,
                KnowledgeErrorCategory.DELETE_INCOMPLETE,
            )
            if job.document_id is None:
                base = await session.get(KnowledgeBase, job.knowledge_base_id, with_for_update=True)
                if base is not None:
                    base.state = KnowledgeBaseState.DELETE_FAILED
            documents = select(KnowledgeDocument).where(
                KnowledgeDocument.knowledge_base_id == job.knowledge_base_id,
                KnowledgeDocument.state.in_(("deleting", "delete_failed")),
            )
            if job.document_id is not None:
                documents = documents.where(KnowledgeDocument.id == job.document_id)
            for document in (
                await session.scalars(documents.order_by(KnowledgeDocument.id).with_for_update())
            ).all():
                document.state = DocumentState.DELETE_FAILED
            await session.flush()
            await session.refresh(job)
            return self._view(job)

    async def resume_pending(self) -> int:
        async with self.session_factory() as session:
            ids = tuple(
                (
                    await session.scalars(
                        select(KnowledgeDeletionJob.id)
                        .where(KnowledgeDeletionJob.state != DeletionState.DELETED)
                        .order_by(KnowledgeDeletionJob.created_at, KnowledgeDeletionJob.id)
                    )
                ).all()
            )
        for job_id in ids:
            await self.resume(job_id)
        return len(ids)

    @staticmethod
    def _view(job: KnowledgeDeletionJob) -> DeletionView:
        return DeletionView(
            id=job.id,
            knowledge_base_id=job.knowledge_base_id,
            document_id=job.document_id,
            state=DeletionState(job.state),
            created_at=job.created_at,
            updated_at=job.updated_at,
            error_category=KnowledgeErrorCategory(job.safe_error_category)
            if job.safe_error_category
            else None,
        )
