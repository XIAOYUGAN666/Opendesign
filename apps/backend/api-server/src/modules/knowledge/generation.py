"""Shared, operation-checkpoint-owned generation preparation and indexing.

Callers hold crud.operation_claim on the original physical connection throughout
these calls. This class neither claims work nor owns another durable journal.
"""

from __future__ import annotations

import asyncio
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import Field
from sqlalchemy import func, or_, select, true, tuple_
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge import crud
from src.modules.knowledge.artifacts.manifest import (
    GenerationArtifact,
    GenerationManifest,
    GenerationMemberVisibility,
    GenerationSource,
    PrivateArtifactModel,
)
from src.modules.knowledge.artifacts.store import ArtifactStore
from src.modules.knowledge.ingestion.checkpoints import (
    CacheAttempt,
    FrozenCanonical,
    GenerationReservation,
    OperationCheckpoint,
    OperationCheckpointConflict,
    PartitionCheckpoint,
    load_operation_checkpoint,
    require_processable_operation,
    write_operation_checkpoint,
)
from src.modules.knowledge.ingestion.stages.embed import EmbeddingStage
from src.modules.knowledge.ingestion.stages.indexing import KnowledgeIndexingStage
from src.modules.knowledge.management import command_hash
from src.modules.knowledge.models import (
    CanonicalRevision,
    GenerationCanonicalRevision,
    IndexGeneration,
    KnowledgeBase,
    KnowledgeDeletionJob,
    KnowledgeDocument,
    KnowledgeGenerationCatalog,
    KnowledgeIngestionJob,
    KnowledgeMutation,
    SourceRevision,
)
from src.modules.knowledge.representation.builder import (
    RepresentationBuilder,
    load_representation_manifest,
)
from src.modules.knowledge.representation.canonical import CanonicalReader, _reference
from src.modules.knowledge.representation.types import (
    IndexCoverage,
    RepresentationManifest,
    RepresentationUnit,
)
from src.modules.knowledge.retrieval.profile import RepresentationProfile
from src.modules.knowledge.schemas import KnowledgeDocumentBatchCommand, KnowledgeDocumentPatch


class GenerationConflict(OperationCheckpointConflict):
    pass


def representation_partitions(
    manifest: RepresentationManifest,
) -> tuple[RepresentationManifest, ...]:
    """Stable UUID order; only complete units enter <=64 / <=8MB partitions."""
    result: list[RepresentationManifest] = []
    units: list[RepresentationUnit] = []
    size = 0
    for unit in sorted(manifest.units, key=lambda item: item.representation_id):
        measured = unit.content_reference.size_bytes
        if measured > 8_000_000:
            raise ValueError("representation exceeds partition input budget")
        if units and (len(units) == 64 or size + measured > 8_000_000):
            result.append(
                manifest.model_copy(
                    update={
                        "units": tuple(units),
                        "artifacts": tuple(dict.fromkeys(u.content_reference for u in units)),
                    }
                )
            )
            units = []
            size = 0
        units.append(unit)
        size += measured
    if units:
        result.append(
            manifest.model_copy(
                update={
                    "units": tuple(units),
                    "artifacts": tuple(dict.fromkeys(u.content_reference for u in units)),
                }
            )
        )
    return tuple(result)


def _pending_manifest(reservation: GenerationReservation) -> GenerationManifest:
    return GenerationManifest(
        generation_id=reservation.generation_id,
        profile=reservation.profile,
        high_water_mark=reservation.high_water_mark,
        canonical_revisions=tuple(
            GenerationSource(
                source_revision_id=x.source_revision_id,
                canonical_revision_id=x.canonical_revision_id,
            )
            for x in reservation.canonical_map
        ),
        member_visibility=reservation.member_visibility,
        indexed_canonical_revision_ids=reservation.indexed_canonical_revision_ids,
        membership_operation_id=reservation.attempt_token
        if reservation.operation_kind != "content"
        else None,
        coverage="partial",
        coverage_gaps=("index_pending",),
        asset_refs=reservation.asset_refs,
    )


def _require_manifest(reservation: GenerationReservation, manifest: GenerationManifest) -> None:
    expected = reservation.ready_manifest or _pending_manifest(reservation)
    if manifest != expected and manifest != _pending_manifest(reservation):
        raise GenerationConflict("generation checkpoint manifest mismatch")


class MembershipAdmission(PrivateArtifactModel):
    ready: Literal[True]
    high_water_mark: int = Field(ge=1, strict=True)
    document_revisions: dict[str, Annotated[int, Field(ge=1, strict=True)]] = Field(
        min_length=1, max_length=100_000
    )


class CatalogRemovalIntent(PrivateArtifactModel):
    scope: Literal["catalog_remove"] = "catalog_remove"
    deletion_job_id: UUID
    document_ids: tuple[UUID, ...] = Field(min_length=1, max_length=100_000)


async def validate_membership_operation(
    session: AsyncSession, operation: KnowledgeMutation, *, allow_terminal: bool = False
) -> tuple[Literal["visibility", "catalog_remove"], tuple[UUID, ...]]:
    """Validate the existing metadata command and its same-TX lifecycle receipt.

    The admission owner stores result.membership only after changing actual DB
    flags/revisions/HWM. No caller supplies a replacement canonical map.
    Proof reads may use every legitimate mutation outcome: a later failed or
    conflicted reconciliation does not undo the acknowledged desired flag.
    Actual work still requires active state and the exact admitted revision.
    """
    if operation.state not in (
        {"queued", "running", "applied", "partial", "conflict", "failed"}
        if allow_terminal
        else {"queued", "running"}
    ):
        raise GenerationConflict("membership operation is not active")
    if command_hash(operation.command_json) != operation.command_sha256:
        raise GenerationConflict("membership command hash mismatch")
    try:
        admission = MembershipAdmission.model_validate(
            (operation.result_json or {}).get("membership")
        )
        catalog = await session.get(KnowledgeGenerationCatalog, 1)
        if catalog is None or admission.high_water_mark > catalog.high_water_mark:
            raise GenerationConflict("membership watermark is not acknowledged")
        scope = operation.command_json.get("scope")
        targets: dict[UUID, tuple[int, bool | None]] = {}
        if scope == "document_patch":
            command = KnowledgeDocumentPatch.model_validate(
                {k: v for k, v in operation.command_json.items() if k != "scope"}
            )
            if command.enabled is None:
                raise GenerationConflict("rename-only mutation has no membership intent")
            targets[operation.document_id] = (command.expected_revision, command.enabled)
        elif scope == "document_batch":
            batch = KnowledgeDocumentBatchCommand.model_validate(
                {k: v for k, v in operation.command_json.items() if k != "scope"}
            )
            if batch.action not in {"enable", "disable"}:
                raise GenerationConflict("batch action has no visibility intent")
            targets = {
                t.document_id: (t.expected_revision, batch.action == "enable")
                for t in batch.targets
            }
        elif scope == "catalog_remove":
            removal = CatalogRemovalIntent.model_validate(operation.command_json)
            if (
                len(set(removal.document_ids)) != len(removal.document_ids)
                or operation.document_id not in removal.document_ids
            ):
                raise GenerationConflict("removal target ownership mismatch")
            deletion = await session.get(KnowledgeDeletionJob, removal.deletion_job_id)
            if (
                deletion is None
                or deletion.knowledge_base_id != operation.knowledge_base_id
                or not deletion.writes_blocked
                or deletion.state not in {"deleting", "delete_failed"}
                or deletion.checkpoint_json.get("catalogMutationId") != str(operation.id)
                or set(deletion.checkpoint_json.get("targetDocumentIds", []))
                != {str(x) for x in removal.document_ids}
                or deletion.checkpoint_json.get("highWaterMark") != admission.high_water_mark
                or (
                    deletion.document_id is not None
                    and set(removal.document_ids) != {deletion.document_id}
                )
            ):
                raise GenerationConflict("removal deletion gate mismatch")
            if deletion.document_id is None:
                heads = set(
                    (
                        await session.scalars(
                            select(GenerationCanonicalRevision.document_id)
                            .join(
                                CanonicalRevision,
                                CanonicalRevision.id
                                == GenerationCanonicalRevision.canonical_revision_id,
                            )
                            .join(
                                SourceRevision,
                                SourceRevision.id == CanonicalRevision.source_revision_id,
                            )
                            .where(
                                GenerationCanonicalRevision.generation_id
                                == catalog.current_generation_id,
                                SourceRevision.knowledge_base_id == deletion.knowledge_base_id,
                            )
                        )
                    ).all()
                )
                if not heads <= set(removal.document_ids):
                    raise GenerationConflict("base removal omitted current heads")
            targets = {d: (0, None) for d in removal.document_ids}
        else:
            raise GenerationConflict("unsupported membership intent")
        outcomes = {
            UUID(x["target_id"]): x["state"]
            for x in (operation.result_json or {}).get("items", [])
            if x.get("state") in {"applied", "skipped"}
        }
        admitted = {UUID(k): v for k, v in admission.document_revisions.items()}
        if (
            not admitted
            or not set(admitted) <= set(targets)
            or (scope == "catalog_remove" and set(admitted) != set(targets))
            or (scope != "catalog_remove" and set(admitted) != set(outcomes) & set(targets))
        ):
            raise GenerationConflict("membership target receipt mismatch")
        for document_id, revision in admitted.items():
            document = await session.get(KnowledgeDocument, document_id)
            if (
                document is None
                or document.knowledge_base_id != operation.knowledge_base_id
                or isinstance(revision, bool)
                or revision < 1
                or (
                    document.revision < revision
                    if allow_terminal
                    else document.revision != revision
                )
            ):
                raise GenerationConflict("membership document revision mismatch")
            before, enabled = targets[document_id]
            if enabled is None:
                if document.state not in {"deleting", "delete_failed", "deleted"}:
                    raise GenerationConflict("removal target is not gated")
            elif document.enabled != enabled or revision != before + (
                outcomes[document_id] == "applied"
            ):
                raise GenerationConflict("visibility acknowledgement mismatch")
            if enabled is True and await crud.current_canonical(session, document_id) is None:
                raise GenerationConflict("enable requires an accepted canonical head")
        return ("catalog_remove" if scope == "catalog_remove" else "visibility"), tuple(
            sorted(admitted)
        )
    except (ValueError, KeyError, TypeError):
        raise GenerationConflict("membership receipt unavailable") from None


async def capture_member_visibility(
    session: AsyncSession, mapping: tuple[FrozenCanonical, ...]
) -> tuple[GenerationMemberVisibility, ...]:
    members = []
    for entry in mapping:
        base = await session.get(KnowledgeBase, entry.knowledge_base_id)
        document = await session.get(KnowledgeDocument, entry.document_id)
        if base is None or document is None or document.knowledge_base_id != base.id:
            raise GenerationConflict("generation member owner unavailable")
        member = GenerationMemberVisibility(
            canonical_revision_id=entry.canonical_revision_id,
            knowledge_base_id=base.id,
            document_id=document.id,
            base_state=base.state,
            document_state=document.state,
            enabled=document.enabled,
            document_revision=document.revision,
        )
        if not member.index_eligible:
            proof = None
            operations = (
                await session.scalars(
                    select(KnowledgeMutation)
                    .where(KnowledgeMutation.knowledge_base_id == base.id)
                    .order_by(KnowledgeMutation.created_at.desc(), KnowledgeMutation.id)
                )
            ).all()
            for operation in operations:
                try:
                    kind, targets = await validate_membership_operation(
                        session, operation, allow_terminal=True
                    )
                except GenerationConflict:
                    continue
                if document.id not in targets:
                    continue
                if (
                    kind == "visibility"
                    and base.state == "active"
                    and document.state in {"active", "processing", "failed"}
                    and not document.enabled
                ):
                    proof = member.model_copy(update={"visibility_operation_id": operation.id})
                elif kind == "catalog_remove":
                    proof = member.model_copy(
                        update={"deletion_job_id": operation.command_json["deletion_job_id"]}
                    )
                if proof is not None:
                    break
            if proof is None:
                raise GenerationConflict("ineligible member has no acknowledged lifecycle journal")
            member = proof
        members.append(member)
    return tuple(members)


async def assert_reservation_current(
    session: AsyncSession,
    loaded: OperationCheckpoint,
    reservation: GenerationReservation,
    *,
    lock_owners: bool = False,
) -> None:
    require_processable_operation(loaded)
    if (
        loaded.attempt_token != reservation.attempt_token
        or loaded.operation.candidate_canonical_id != reservation.candidate_canonical_id
    ):
        raise GenerationConflict("operation attempt changed")
    catalog = await session.get(
        KnowledgeGenerationCatalog, 1, with_for_update=lock_owners, populate_existing=lock_owners
    )
    if (
        catalog is None
        or catalog.revision != reservation.expected_catalog_revision
        or catalog.high_water_mark != reservation.high_water_mark
    ):
        raise GenerationConflict("catalog revision or mutation watermark changed")
    for base_id in sorted({x.knowledge_base_id for x in reservation.canonical_map}):
        base = await session.get(
            KnowledgeBase, base_id, with_for_update=lock_owners, populate_existing=lock_owners
        )
        if base is None:
            raise GenerationConflict("generation base unavailable")
    for entry in sorted(reservation.canonical_map, key=lambda x: x.document_id):
        document = await session.get(
            KnowledgeDocument,
            entry.document_id,
            with_for_update=lock_owners,
            populate_existing=lock_owners,
        )
        if document is None or document.knowledge_base_id != entry.knowledge_base_id:
            raise GenerationConflict("generation document unavailable")
    for entry in sorted(reservation.canonical_map, key=lambda x: x.canonical_revision_id):
        canonical = await session.get(
            CanonicalRevision,
            entry.canonical_revision_id,
            with_for_update=lock_owners,
            populate_existing=lock_owners,
        )
        source = await session.get(SourceRevision, entry.source_revision_id)
        if (
            canonical is None
            or source is None
            or canonical.document_id != entry.document_id
            or canonical.source_revision_id != source.id
            or source.document_id != entry.document_id
            or source.knowledge_base_id != entry.knowledge_base_id
            or canonical.manifest_sha256 != entry.manifest_sha256
        ):
            raise GenerationConflict("frozen canonical ownership changed")
    current_visibility = await capture_member_visibility(session, reservation.canonical_map)
    if {m.canonical_revision_id: m.visibility_key for m in current_visibility} != {
        m.canonical_revision_id: m.visibility_key for m in reservation.member_visibility
    }:
        raise GenerationConflict("generation visibility changed")
    if reservation.operation_kind == "content":
        owner = await session.get(KnowledgeDocument, reservation.changed_document_id)
        base = await session.get(KnowledgeBase, loaded.operation.knowledge_base_id)
        if (
            owner is None
            or base is None
            or base.state != "active"
            or owner.state not in {"active", "processing", "failed"}
        ):
            raise GenerationConflict("content target is not management writable")
    else:
        if not isinstance(loaded.operation, KnowledgeMutation):
            raise GenerationConflict("membership requires metadata mutation")
        kind, _ = await validate_membership_operation(session, loaded.operation)
        if kind != reservation.operation_kind:
            raise GenerationConflict("membership operation discriminator mismatch")


class GenerationCoordinator:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        store: ArtifactStore,
        reader: CanonicalReader,
        builder: RepresentationBuilder,
        embedding: EmbeddingStage,
        indexing: KnowledgeIndexingStage,
    ) -> None:
        self.sessions = session_factory
        self.store = store
        self.reader = reader
        self.builder = builder
        self.embedding = embedding
        self.indexing = indexing

    async def prepare(
        self,
        *,
        operation_id: UUID,
        source_revision_id: UUID,
        canonical_revision_id: UUID,
        profile: RepresentationProfile,
    ) -> GenerationManifest:
        async with self.sessions.begin() as session:
            # Catalog -> operation -> bases/documents/canonicals; no FS/provider work here.
            catalog = await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
            loaded = await load_operation_checkpoint(session, operation_id, for_update=True)
            require_processable_operation(loaded)
            if (
                isinstance(loaded.operation, KnowledgeMutation)
                and loaded.operation.command_json.get("scope") != "chunk_revision"
            ):
                raise GenerationConflict("content preparation requires a content command")
            checkpoint = loaded.checkpoint
            if loaded.operation.candidate_canonical_id != canonical_revision_id or catalog is None:
                raise GenerationConflict("candidate reservation changed")
            canonical = await session.get(CanonicalRevision, canonical_revision_id)
            source = await session.get(SourceRevision, source_revision_id)
            if (
                canonical is None
                or source is None
                or canonical.source_revision_id != source.id
                or canonical.document_id != loaded.operation.document_id
                or source.knowledge_base_id != loaded.operation.knowledge_base_id
                or (
                    isinstance(loaded.operation, KnowledgeIngestionJob)
                    and loaded.operation.source_revision_id != source.id
                )
            ):
                raise GenerationConflict("candidate source ownership mismatch")
            current = await crud.current_canonical(session, canonical.document_id)
            if (
                current is not None
                and current.id != canonical.id
                and canonical.parent_canonical_revision_id != current.id
            ):
                raise GenerationConflict("candidate parent stale; explicit rebase required")
            previous = checkpoint.generation_reservation
            if (
                previous is not None
                and previous.candidate_canonical_id == canonical.id
                and previous.profile == profile
                and previous.attempt_token == loaded.attempt_token
                and previous.expected_catalog_revision == catalog.revision
                and previous.high_water_mark == catalog.high_water_mark
            ):
                reservation = previous
            else:
                rows = (
                    (
                        await session.execute(
                            select(CanonicalRevision, SourceRevision)
                            .join(
                                GenerationCanonicalRevision,
                                GenerationCanonicalRevision.canonical_revision_id
                                == CanonicalRevision.id,
                            )
                            .join(
                                SourceRevision,
                                SourceRevision.id == CanonicalRevision.source_revision_id,
                            )
                            .where(
                                GenerationCanonicalRevision.generation_id
                                == catalog.current_generation_id,
                            )
                        )
                    ).all()
                    if catalog.current_generation_id
                    else []
                )
                mapping = {
                    c.document_id: FrozenCanonical(
                        knowledge_base_id=s.knowledge_base_id,
                        document_id=c.document_id,
                        source_revision_id=s.id,
                        canonical_revision_id=c.id,
                        manifest_sha256=c.manifest_sha256,
                    )
                    for c, s in rows
                }
                mapping[canonical.document_id] = FrozenCanonical(
                    knowledge_base_id=source.knowledge_base_id,
                    document_id=source.document_id,
                    source_revision_id=source.id,
                    canonical_revision_id=canonical.id,
                    manifest_sha256=canonical.manifest_sha256,
                )
                frozen = tuple(mapping[k] for k in sorted(mapping))
                visibility = await capture_member_visibility(session, frozen)
                reservation = GenerationReservation(
                    generation_id=uuid4(),
                    attempt_token=loaded.attempt_token,
                    changed_document_id=canonical.document_id,
                    candidate_canonical_id=canonical.id,
                    profile=profile,
                    expected_catalog_revision=catalog.revision,
                    high_water_mark=catalog.high_water_mark,
                    canonical_map=frozen,
                    member_visibility=visibility,
                    indexed_canonical_revision_ids=tuple(
                        m.canonical_revision_id for m in visibility if m.index_eligible
                    ),
                )
                await assert_reservation_current(session, loaded, reservation)
                checkpoint = checkpoint.model_copy(
                    update={
                        "source_revision_id": source.id,
                        "candidate_canonical_id": canonical.id,
                        "candidate_history": tuple(
                            dict.fromkeys(
                                (
                                    *checkpoint.candidate_history,
                                    *(
                                        (checkpoint.candidate_canonical_id,)
                                        if checkpoint.candidate_canonical_id is not None
                                        and checkpoint.candidate_canonical_id != canonical.id
                                        else ()
                                    ),
                                )
                            )
                        ),
                        "generation_reservation": reservation,
                        "generation_history": (
                            *checkpoint.generation_history,
                            *((previous,) if previous else ()),
                        ),
                    }
                )
                write_operation_checkpoint(loaded.operation, checkpoint)
        return await self._materialize_reservation(operation_id, reservation)

    async def prepare_membership(
        self, *, operation_id: UUID, profile: RepresentationProfile
    ) -> GenerationManifest:
        async with self.sessions.begin() as session:
            catalog = await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
            loaded = await load_operation_checkpoint(session, operation_id, for_update=True)
            require_processable_operation(loaded)
            if (
                catalog is None
                or not isinstance(loaded.operation, KnowledgeMutation)
                or loaded.operation.candidate_canonical_id is not None
            ):
                raise GenerationConflict("membership requires an admitted metadata operation")
            kind, targets = await validate_membership_operation(session, loaded.operation)
            rows = (
                (
                    await session.execute(
                        select(CanonicalRevision, SourceRevision)
                        .join(
                            GenerationCanonicalRevision,
                            GenerationCanonicalRevision.canonical_revision_id
                            == CanonicalRevision.id,
                        )
                        .join(
                            SourceRevision,
                            SourceRevision.id == CanonicalRevision.source_revision_id,
                        )
                        .where(
                            GenerationCanonicalRevision.generation_id
                            == catalog.current_generation_id
                        )
                    )
                ).all()
                if catalog.current_generation_id
                else []
            )
            frozen = tuple(
                sorted(
                    (
                        FrozenCanonical(
                            knowledge_base_id=s.knowledge_base_id,
                            document_id=c.document_id,
                            source_revision_id=s.id,
                            canonical_revision_id=c.id,
                            manifest_sha256=c.manifest_sha256,
                        )
                        for c, s in rows
                        if kind != "catalog_remove" or c.document_id not in targets
                    ),
                    key=lambda x: x.document_id,
                )
            )
            visibility = await capture_member_visibility(session, frozen)
            previous = loaded.checkpoint.generation_reservation
            if (
                previous is not None
                and previous.operation_kind == kind
                and previous.profile == profile
                and previous.canonical_map == frozen
                and previous.expected_catalog_revision == catalog.revision
                and previous.high_water_mark == catalog.high_water_mark
                and {m.canonical_revision_id: m.visibility_key for m in previous.member_visibility}
                == {m.canonical_revision_id: m.visibility_key for m in visibility}
            ):
                reservation = previous
            else:
                reservation = GenerationReservation(
                    generation_id=uuid4(),
                    operation_kind=kind,
                    attempt_token=loaded.attempt_token,
                    changed_document_id=None,
                    candidate_canonical_id=None,
                    profile=profile,
                    expected_catalog_revision=catalog.revision,
                    high_water_mark=catalog.high_water_mark,
                    canonical_map=frozen,
                    member_visibility=visibility,
                    indexed_canonical_revision_ids=tuple(
                        m.canonical_revision_id for m in visibility if m.index_eligible
                    ),
                )
                await assert_reservation_current(session, loaded, reservation)
                write_operation_checkpoint(
                    loaded.operation,
                    loaded.checkpoint.model_copy(
                        update={
                            "generation_reservation": reservation,
                            "generation_history": (
                                *loaded.checkpoint.generation_history,
                                *((previous,) if previous else ()),
                            ),
                        }
                    ),
                )
        return await self._materialize_reservation(operation_id, reservation)

    async def _materialize_reservation(
        self, operation_id: UUID, reservation: GenerationReservation
    ) -> GenerationManifest:
        # Reservation UUID/full map are durable before any derived artifact work.
        if not reservation.asset_refs:
            assets: list[GenerationArtifact] = []
            for entry in reservation.canonical_map:
                canonical = await self._canonical(entry)
                manifest = await self.reader.load_manifest(canonical)
                assets.extend(manifest.artifacts)
                assets.append(
                    GenerationArtifact(
                        knowledge_base_id=entry.knowledge_base_id,
                        document_id=entry.document_id,
                        version_id=entry.canonical_revision_id,
                        relative_path="manifests/canonical.json",
                        sha256=manifest.sha256,
                        size_bytes=len(manifest.to_bytes()),
                    )
                )
            reservation = reservation.model_copy(update={"asset_refs": tuple(assets)})
            await self._save(operation_id, reservation)
        return reservation.ready_manifest or _pending_manifest(reservation)

    async def _canonical(self, entry: FrozenCanonical) -> CanonicalRevision:
        async with self.sessions() as session:
            canonical = await session.get(CanonicalRevision, entry.canonical_revision_id)
            if canonical is None or canonical.manifest_sha256 != entry.manifest_sha256:
                raise GenerationConflict("frozen canonical unavailable")
            return canonical

    async def _load(
        self, operation_id: UUID, manifest: GenerationManifest
    ) -> GenerationReservation:
        async with self.sessions() as session:
            loaded = await load_operation_checkpoint(session, operation_id)
            reservation = loaded.checkpoint.generation_reservation
            if reservation is None:
                raise GenerationConflict("generation reservation unavailable")
            _require_manifest(reservation, manifest)
            await assert_reservation_current(session, loaded, reservation)
            await self._authorize_effect(session, loaded, reservation)
            return reservation

    @staticmethod
    async def _authorize_effect(
        session: AsyncSession, loaded: OperationCheckpoint, reservation: GenerationReservation
    ) -> None:
        """Authorize from one final READ COMMITTED statement after all scope reads.

        Earlier ORM instances can predate a concurrent commit. This statement
        refreshes the operation and binds catalog/reservation/metadata intent in
        the same snapshot, without locks across external work. A request already
        authorized here may finish; every subsequent effect must authorize again.
        """
        operation = loaded.operation
        operation_type = type(operation)
        statement = (
            select(
                operation_type,
                KnowledgeGenerationCatalog.revision,
                KnowledgeGenerationCatalog.high_water_mark,
            )
            .select_from(operation_type)
            .join(KnowledgeGenerationCatalog, true())
            .where(
                operation_type.id == operation.id,
                operation_type.knowledge_base_id == operation.knowledge_base_id,
                operation_type.document_id == operation.document_id,
                KnowledgeGenerationCatalog.id == 1,
            )
        )
        if isinstance(operation, KnowledgeIngestionJob):
            statement = statement.where(
                KnowledgeIngestionJob.source_revision_id == operation.source_revision_id,
                KnowledgeIngestionJob.checkpoint_json["generation_reservation"]
                == reservation.model_dump(mode="json"),
            )
        else:
            statement = statement.where(
                KnowledgeMutation.command_json == operation.command_json,
                KnowledgeMutation.command_sha256 == operation.command_sha256,
                KnowledgeMutation.expected_canonical_id == operation.expected_canonical_id,
                KnowledgeMutation.result_json["checkpoint"]["generation_reservation"]
                == reservation.model_dump(mode="json"),
            )
            if reservation.operation_kind != "content":
                metadata = operation.result_json or {}
                admission = MembershipAdmission.model_validate(metadata.get("membership"))
                matching_targets = (
                    select(func.count())
                    .select_from(KnowledgeDocument)
                    .where(
                        tuple_(KnowledgeDocument.id, KnowledgeDocument.revision).in_(
                            [(UUID(k), v) for k, v in admission.document_revisions.items()]
                        ),
                        KnowledgeDocument.knowledge_base_id == operation.knowledge_base_id,
                    )
                )
                if reservation.operation_kind == "visibility":
                    enabled = (
                        operation.command_json["enabled"]
                        if operation.command_json["scope"] == "document_patch"
                        else operation.command_json["action"] == "enable"
                    )
                    matching_targets = matching_targets.where(
                        KnowledgeDocument.enabled == enabled,
                        KnowledgeDocument.state.in_({"active", "processing", "failed"}),
                    )
                else:
                    intent = CatalogRemovalIntent.model_validate(operation.command_json)
                    matching_targets = matching_targets.where(
                        KnowledgeDocument.state.in_({"deleting", "delete_failed", "deleted"})
                    )
                    deletion_scope = (
                        or_(
                            KnowledgeDeletionJob.document_id.is_(None),
                            KnowledgeDeletionJob.document_id == intent.document_ids[0],
                        )
                        if len(intent.document_ids) == 1
                        else KnowledgeDeletionJob.document_id.is_(None)
                    )
                    statement = statement.where(
                        select(KnowledgeDeletionJob.id)
                        .where(
                            KnowledgeDeletionJob.id == intent.deletion_job_id,
                            KnowledgeDeletionJob.knowledge_base_id == operation.knowledge_base_id,
                            KnowledgeDeletionJob.writes_blocked.is_(True),
                            KnowledgeDeletionJob.state.in_({"deleting", "delete_failed"}),
                            KnowledgeDeletionJob.checkpoint_json.contains(
                                {
                                    "catalogMutationId": str(operation.id),
                                    "targetDocumentIds": [str(x) for x in intent.document_ids],
                                    "highWaterMark": admission.high_water_mark,
                                }
                            ),
                            func.jsonb_array_length(
                                KnowledgeDeletionJob.checkpoint_json["targetDocumentIds"]
                            )
                            == len(intent.document_ids),
                            deletion_scope,
                        )
                        .exists()
                    )
                statement = statement.where(
                    KnowledgeMutation.result_json["membership"] == metadata["membership"],
                    KnowledgeMutation.result_json["items"] == metadata["items"]
                    if "items" in metadata
                    else KnowledgeMutation.result_json["items"].is_(None),
                    matching_targets.scalar_subquery() == len(admission.document_revisions),
                )
        row = (
            await session.execute(statement.execution_options(populate_existing=True))
        ).one_or_none()
        if row is None:
            raise GenerationConflict("operation authorization changed before effect")
        current, revision, high_water_mark = row
        attempt_token = (
            current.generation
            if isinstance(current, KnowledgeIngestionJob)
            else current.candidate_canonical_id or current.id
        )
        require_processable_operation(
            OperationCheckpoint(current, loaded.checkpoint, attempt_token)
        )
        if (
            attempt_token != reservation.attempt_token
            or current.candidate_canonical_id != reservation.candidate_canonical_id
            or revision != reservation.expected_catalog_revision
            or high_water_mark != reservation.high_water_mark
        ):
            raise GenerationConflict("operation attempt or catalog changed before effect")

    async def _save(self, operation_id: UUID, reservation: GenerationReservation) -> None:
        async with self.sessions.begin() as session:
            loaded = await load_operation_checkpoint(session, operation_id, for_update=True)
            current = loaded.checkpoint.generation_reservation
            if (
                current is None
                or current.generation_id != reservation.generation_id
                or current.attempt_token != reservation.attempt_token
            ):
                raise GenerationConflict("generation attempt changed")
            await assert_reservation_current(session, loaded, reservation)
            write_operation_checkpoint(
                loaded.operation,
                loaded.checkpoint.model_copy(update={"generation_reservation": reservation}),
            )

    async def index(
        self, *, operation_id: UUID, manifest: GenerationManifest
    ) -> tuple[IndexCoverage, ...]:
        reservation = await self._load(operation_id, manifest)
        if not reservation.representations_prepared:
            await self.prepare_representations(operation_id=operation_id, manifest=manifest)
            reservation = await self._load(operation_id, manifest)
        # A global snapshot is one integrity boundary. Check *every* canonical
        # before the first partition effect, even if the corrupt document sorts last.
        published = await self._published_generation(reservation)
        previous_assets = set(published.asset_refs) if published else set()
        reusable_versions = {
            ref.version_id for ref in reservation.representation_manifests if ref in previous_assets
        }
        for entry in reservation.canonical_map:
            await self.reader.load_manifest(await self._canonical(entry))
        if not reservation.index_prepared:
            await self._load(operation_id, manifest)
            await self.indexing.store.ensure_generation(
                generation_id=reservation.generation_id, profile=reservation.profile
            )
            reservation = reservation.model_copy(update={"index_prepared": True})
            await self._save(operation_id, reservation)
        for entry in reservation.canonical_map:
            if entry.canonical_revision_id not in reservation.indexed_canonical_revision_ids:
                continue
            representations = await self._representation(entry, reservation)
            for ordinal, partition in enumerate(representation_partitions(representations)):
                key = (entry.canonical_revision_id, ordinal)
                progress = next(
                    (
                        p
                        for p in reservation.partitions
                        if (p.canonical_revision_id, p.ordinal) == key
                    ),
                    None,
                )
                expected = tuple(u.representation_id for u in partition.units)
                if progress is None:
                    progress = PartitionCheckpoint(
                        canonical_revision_id=entry.canonical_revision_id,
                        ordinal=ordinal,
                        manifest_sha256=partition.sha256,
                        expected_representation_ids=expected,
                        input_size_bytes=sum(
                            u.content_reference.size_bytes for u in partition.units
                        ),
                    )
                    historical = await self._historical_cache(
                        operation_id, reservation, entry, progress
                    )
                    if historical is not None:
                        progress = progress.model_copy(update={"attempts": (historical,)})
                        reservation = self._partition(reservation, progress)
                        await self._save(operation_id, reservation)
                elif (
                    progress.manifest_sha256 != partition.sha256
                    or progress.expected_representation_ids != expected
                ):
                    raise GenerationConflict("partition input or manifest changed")
                cached = progress.attempts[-1].cache_record if progress.attempts else None
                if cached is None:
                    # Always use a new attempt after an unrecorded write; no orphan discovery.
                    attempt = CacheAttempt(
                        batch_name=f"g{reservation.generation_id.hex}_p{ordinal}_a{uuid4().hex}"
                    )
                    progress = progress.model_copy(
                        update={"attempts": (*progress.attempts, attempt)}
                    )
                    reservation = self._partition(reservation, progress)
                    await self._save(operation_id, reservation)
                attempt = progress.attempts[-1]
                if cached is not None and cached.operation_id != operation_id:
                    raise GenerationConflict("cache record operation scope mismatch")
                await self._load(operation_id, manifest)

                async def request_guard() -> None:
                    await self._load(operation_id, manifest)

                reusable = None
                if (
                    cached is None
                    and published is not None
                    and entry.canonical_revision_id in reusable_versions
                ):
                    reusable = await self.indexing.store.read_reusable_embeddings(
                        partition, generation_id=published.generation_id
                    )
                embedded = await self.embedding.embed(
                    operation_id,
                    attempt.batch_name,
                    partition,
                    cached=cached,
                    guard=request_guard,
                    reusable=reusable,
                )
                progress = progress.model_copy(
                    update={
                        "attempts": (
                            *progress.attempts[:-1],
                            attempt.model_copy(update={"cache_record": embedded.cache_record}),
                        )
                    }
                )
                reservation = self._partition(reservation, progress)
                await self._save(operation_id, reservation)
                await self._load(operation_id, manifest)
                coverage = await (
                    self.indexing.verify(
                        partition, embedded.batch, generation_id=reservation.generation_id
                    )
                    if progress.coverage
                    else self.indexing.index(
                        partition, embedded.batch, generation_id=reservation.generation_id
                    )
                )
                self._validate_coverage(reservation, progress, coverage)
                progress = progress.model_copy(update={"coverage": coverage})
                reservation = self._partition(reservation, progress)
                await self._save(operation_id, reservation)
        return tuple(p.coverage for p in reservation.partitions if p.coverage is not None)

    async def prepare_representations(
        self, *, operation_id: UUID, manifest: GenerationManifest
    ) -> tuple[GenerationArtifact, ...]:
        """Certify actual A2 output for CHUNKED; index consumes these same receipts."""
        reservation = await self._load(operation_id, manifest)
        for entry in reservation.canonical_map:
            await self.reader.load_manifest(await self._canonical(entry))
        refs = list(reservation.representation_manifests)
        published = (
            await self._published_generation(reservation)
            if not reservation.representations_prepared
            else None
        )
        relative_path = f"representations/{reservation.profile.sha256}/manifest.json"
        prior_refs = {
            ref.version_id: ref
            for ref in (published.asset_refs if published else ())
            if ref.relative_path == relative_path
        }
        for entry in reservation.canonical_map:
            if entry.canonical_revision_id not in reservation.indexed_canonical_revision_ids:
                continue
            if any(r.version_id == entry.canonical_revision_id for r in refs):
                await self._representation(entry, reservation)
                continue
            if (known := prior_refs.get(entry.canonical_revision_id)) is not None:
                refs.append(known)
                reservation = reservation.model_copy(
                    update={"representation_manifests": tuple(refs)}
                )
                await self._representation(entry, reservation)
                await self._save(operation_id, reservation)
                continue
            for historical in await self._history(operation_id, reservation, entry):
                known = next(
                    (
                        r
                        for r in historical.representation_manifests
                        if r.version_id == entry.canonical_revision_id
                    ),
                    None,
                )
                if known is not None:
                    refs.append(known)
                    reservation = reservation.model_copy(
                        update={"representation_manifests": tuple(refs)}
                    )
                    await self._representation(entry, reservation)
                    await self._save(operation_id, reservation)
                    break
            if any(r.version_id == entry.canonical_revision_id for r in refs):
                continue
            result = await self.builder.build(await self._canonical(entry), reservation.profile)
            ref = GenerationArtifact(
                knowledge_base_id=entry.knowledge_base_id,
                document_id=entry.document_id,
                version_id=entry.canonical_revision_id,
                relative_path=f"representations/{reservation.profile.sha256}/manifest.json",
                sha256=result.sha256,
                size_bytes=len(result.to_bytes()),
            )
            refs.append(ref)
            reservation = reservation.model_copy(update={"representation_manifests": tuple(refs)})
            await self._representation(entry, reservation)
            await self._save(operation_id, reservation)
        if not reservation.representations_prepared:
            reservation = reservation.model_copy(update={"representations_prepared": True})
            await self._save(operation_id, reservation)
        return reservation.representation_manifests

    async def _published_generation(
        self, reservation: GenerationReservation
    ) -> GenerationManifest | None:
        async with self.sessions() as session:
            catalog = await session.get(KnowledgeGenerationCatalog, 1)
            if (
                catalog is None
                or catalog.revision != reservation.expected_catalog_revision
                or catalog.current_generation_id is None
            ):
                return None
            row = await session.get(IndexGeneration, catalog.current_generation_id)
            if row is None or row.state != "published":
                raise GenerationConflict("published generation receipt unavailable")
            manifest = GenerationManifest.model_validate(row.manifest_json)
            if manifest.generation_id != row.id or manifest.sha256 != row.manifest_sha256:
                raise GenerationConflict("published generation receipt identity mismatch")
        return manifest if manifest.profile == reservation.profile else None

    async def _history(
        self, operation_id: UUID, reservation: GenerationReservation, entry: FrozenCanonical
    ) -> tuple[GenerationReservation, ...]:
        async with self.sessions() as session:
            loaded = await load_operation_checkpoint(session, operation_id)
            return tuple(
                h
                for h in reversed(loaded.checkpoint.generation_history)
                if h.profile == reservation.profile and entry in h.canonical_map
            )

    async def _historical_cache(
        self,
        operation_id: UUID,
        reservation: GenerationReservation,
        entry: FrozenCanonical,
        partition: PartitionCheckpoint,
    ) -> CacheAttempt | None:
        # Only committed records in this operation's existing checkpoint are
        # candidates. Never inspect/discover an unrecorded cache filename.
        for historical in await self._history(operation_id, reservation, entry):
            for prior in historical.partitions:
                if (
                    prior.canonical_revision_id != partition.canonical_revision_id
                    or prior.ordinal != partition.ordinal
                    or prior.manifest_sha256 != partition.manifest_sha256
                    or prior.expected_representation_ids != partition.expected_representation_ids
                    or prior.input_size_bytes != partition.input_size_bytes
                ):
                    continue
                for attempt in reversed(prior.attempts):
                    record = attempt.cache_record
                    if record is None:
                        continue
                    if record.operation_id != operation_id:
                        raise GenerationConflict("historical cache escaped operation scope")
                    # B revalidates input files, profile, canonical, complete
                    # partition digest, input hashes and trusted cache bytes.
                    # No historical index coverage is copied to the new target.
                    return attempt
        return None

    async def _representation(
        self, entry: FrozenCanonical, reservation: GenerationReservation
    ) -> RepresentationManifest:
        ref = next(
            (
                r
                for r in reservation.representation_manifests
                if r.version_id == entry.canonical_revision_id
            ),
            None,
        )
        if (
            ref is None
            or (ref.knowledge_base_id, ref.document_id)
            != (entry.knowledge_base_id, entry.document_id)
            or ref.size_bytes > 8_000_000
        ):
            raise GenerationConflict("trusted representation receipt unavailable")

        def read() -> RepresentationManifest:
            with self.store.open_verified(_reference(ref)) as stream:
                data = stream.read(8_000_001)
            value = load_representation_manifest(self.store, data)
            if (
                value.to_bytes() != data
                or value.canonical_revision_id != entry.canonical_revision_id
                or value.source_revision_id != entry.source_revision_id
                or value.profile != reservation.profile
            ):
                raise GenerationConflict("representation receipt identity mismatch")
            for asset in value.artifacts:
                if (asset.knowledge_base_id, asset.document_id, asset.version_id) != (
                    entry.knowledge_base_id,
                    entry.document_id,
                    entry.canonical_revision_id,
                ):
                    raise GenerationConflict("representation asset ownership mismatch")
                with self.store.open_verified(_reference(asset)):
                    pass
            return value

        return await asyncio.to_thread(read)

    @staticmethod
    def _partition(
        reservation: GenerationReservation, progress: PartitionCheckpoint
    ) -> GenerationReservation:
        key = (progress.canonical_revision_id, progress.ordinal)
        others = tuple(
            p for p in reservation.partitions if (p.canonical_revision_id, p.ordinal) != key
        )
        return reservation.model_copy(
            update={
                "partitions": tuple(
                    sorted((*others, progress), key=lambda p: (p.canonical_revision_id, p.ordinal))
                )
            }
        )

    @staticmethod
    def _validate_coverage(
        reservation: GenerationReservation, progress: PartitionCheckpoint, coverage: IndexCoverage
    ) -> None:
        if (
            coverage.generation_id != reservation.generation_id
            or coverage.canonical_revision_id != progress.canonical_revision_id
            or set(coverage.expected_representation_ids)
            != set(progress.expected_representation_ids)
            or set(coverage.indexed_representation_ids) | {UUID(k) for k in coverage.failures}
            != set(progress.expected_representation_ids)
        ):
            raise GenerationConflict("index coverage scope or attribution mismatch")

    async def mark_ready(
        self,
        *,
        operation_id: UUID,
        manifest: GenerationManifest,
        coverage: tuple[IndexCoverage, ...],
    ) -> GenerationManifest:
        reservation = await self._load(operation_id, manifest)
        if not reservation.index_prepared:
            raise GenerationConflict("generation index preparation is not acknowledged")
        if tuple(p.coverage for p in reservation.partitions) != coverage:
            raise GenerationConflict("index coverage checkpoint mismatch")
        assets = list(reservation.asset_refs)
        gaps: list[str] = []
        expected_partitions = []
        for entry in reservation.canonical_map:
            canonical = await self._canonical(entry)
            # Whole canonical closure is verified again before association/sealing.
            await self.reader.load_manifest(canonical)
            if entry.canonical_revision_id not in reservation.indexed_canonical_revision_ids:
                continue
            representations = await self._representation(entry, reservation)
            gaps.extend(
                f"{entry.canonical_revision_id}:{gap}" for gap in representations.coverage_gaps
            )
            assets.extend(representations.artifacts)
            ref = GenerationArtifact(
                knowledge_base_id=entry.knowledge_base_id,
                document_id=entry.document_id,
                version_id=entry.canonical_revision_id,
                relative_path=f"representations/{reservation.profile.sha256}/manifest.json",
                sha256=representations.sha256,
                size_bytes=len(representations.to_bytes()),
            )
            with self.store.open_verified(_reference(ref)):
                pass
            assets.append(ref)
            for ordinal, partition in enumerate(representation_partitions(representations)):
                progress = next(
                    (
                        p
                        for p in reservation.partitions
                        if p.canonical_revision_id == entry.canonical_revision_id
                        and p.ordinal == ordinal
                    ),
                    None,
                )
                if (
                    progress is None
                    or progress.coverage is None
                    or progress.manifest_sha256 != partition.sha256
                ):
                    raise GenerationConflict("generation partition is unverified")
                self._validate_coverage(reservation, progress, progress.coverage)
                expected_partitions.append((entry.canonical_revision_id, ordinal))
                gaps.extend(
                    f"{key}:{value}" for key, value in sorted(progress.coverage.failures.items())
                )
        if set(expected_partitions) != {
            (p.canonical_revision_id, p.ordinal) for p in reservation.partitions
        }:
            raise GenerationConflict("unexpected generation partition")
        unique_assets = tuple(
            sorted(
                set(assets),
                key=lambda a: (a.knowledge_base_id, a.document_id, a.version_id, a.relative_path),
            )
        )
        final = _pending_manifest(reservation).model_copy(
            update={
                "asset_refs": unique_assets,
                "coverage": "partial" if gaps else "complete",
                "coverage_gaps": tuple(dict.fromkeys(gaps)),
            }
        )
        # GenerationManifest is BaseModel: validate updates at the trust boundary.
        final = GenerationManifest.model_validate(final.model_dump())
        async with self.sessions.begin() as session:
            await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
            loaded = await load_operation_checkpoint(session, operation_id, for_update=True)
            if loaded.checkpoint.generation_reservation != reservation:
                raise GenerationConflict("generation progress changed")
            await assert_reservation_current(session, loaded, reservation, lock_owners=True)
            existing = await session.get(IndexGeneration, final.generation_id, with_for_update=True)
            if existing is None:
                session.add(
                    IndexGeneration(
                        id=final.generation_id,
                        manifest_json=final.model_dump(mode="json"),
                        manifest_sha256=final.sha256,
                        state="building",
                    )
                )
                await session.flush()
                session.add_all(
                    GenerationCanonicalRevision(
                        generation_id=final.generation_id,
                        canonical_revision_id=e.canonical_revision_id,
                        source_revision_id=e.source_revision_id,
                        document_id=e.document_id,
                    )
                    for e in reservation.canonical_map
                )
                await session.flush()
                existing = await session.get(IndexGeneration, final.generation_id)
                assert existing is not None
                existing.state = "ready"
            else:
                rows = (
                    await session.execute(
                        select(
                            GenerationCanonicalRevision.canonical_revision_id,
                            GenerationCanonicalRevision.source_revision_id,
                            GenerationCanonicalRevision.document_id,
                        ).where(GenerationCanonicalRevision.generation_id == final.generation_id)
                    )
                ).all()
                if (
                    existing.manifest_sha256 != final.sha256
                    or existing.manifest_json != final.model_dump(mode="json")
                    or existing.state not in {"ready", "published", "superseded"}
                    or set(rows)
                    != {
                        (e.canonical_revision_id, e.source_revision_id, e.document_id)
                        for e in reservation.canonical_map
                    }
                ):
                    raise GenerationConflict("immutable generation replay mismatch")
            write_operation_checkpoint(
                loaded.operation,
                loaded.checkpoint.model_copy(
                    update={
                        "generation_reservation": reservation.model_copy(
                            update={"ready_manifest": final}
                        )
                    }
                ),
            )
        return final
