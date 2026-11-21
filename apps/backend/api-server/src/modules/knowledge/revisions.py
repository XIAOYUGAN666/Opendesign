"""Claimed canonical edits and metadata reconciliation using the shared generation owner."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge import crud
from src.modules.knowledge.artifacts.manifest import (
    CanonicalManifest,
    GenerationArtifact,
    GenerationManifest,
    _read_manifest,
)
from src.modules.knowledge.artifacts.store import (
    ArtifactIds,
    ArtifactReference,
    ArtifactStore,
    ArtifactStoreError,
)
from src.modules.knowledge.enums import IngestionStage, KnowledgeErrorCategory
from src.modules.knowledge.exceptions import KnowledgeRevisionConflict
from src.modules.knowledge.generation import GenerationConflict, GenerationCoordinator
from src.modules.knowledge.indexing.publication_events import retire_projection
from src.modules.knowledge.ingestion.checkpoints import (
    CheckpointArtifact,
    OperationCheckpointConflict,
    load_operation_checkpoint,
    require_processable_operation,
    write_operation_checkpoint,
)
from src.modules.knowledge.ingestion.stages.embed import EmbeddingRecoveryCache
from src.modules.knowledge.ingestion.stages.normalize import AssetReference
from src.modules.knowledge.integrations.qdrant import QdrantIntegrationError
from src.modules.knowledge.management import (
    RevisionChunk,
    apply_chunk_command,
    asset_uuid,
    body_view,
    read_mutation_command,
    validate_source_links,
)
from src.modules.knowledge.models import (
    CanonicalRevision,
    IndexGeneration,
    KnowledgeBase,
    KnowledgeDocument,
    KnowledgeGenerationCatalog,
    KnowledgeMutation,
)
from src.modules.knowledge.publication import (
    CatalogConflict,
    GenerationNotReady,
    GenerationRollbackIntent,
    PublicationService,
)
from src.modules.knowledge.representation.canonical import (
    CanonicalReader,
    CanonicalWriter,
    canonical_from_content,
)
from src.modules.knowledge.representation.types import CanonicalBody
from src.modules.knowledge.retrieval.contracts import SourceLocation
from src.modules.knowledge.retrieval.profile import RepresentationProfile
from src.modules.knowledge.schemas import KnowledgeOperationItem


@dataclass(frozen=True)
class PreparedRevision:
    operation_id: UUID
    candidate_id: UUID
    parent: CanonicalRevision
    manifest: CanonicalManifest


def _terminal_state(items: tuple[KnowledgeOperationItem, ...]) -> str:
    successful = sum(item.state in {"applied", "skipped"} for item in items)
    return (
        "applied"
        if successful == len(items)
        else "partial"
        if successful
        else "conflict"
        if all(item.state == "conflict" for item in items)
        else "failed"
    )


class KnowledgeRevisionPublisher:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        store: ArtifactStore,
        writer: CanonicalWriter,
        reader: CanonicalReader,
        coordinator: GenerationCoordinator,
        publication: PublicationService,
        *,
        profile: RepresentationProfile,
        cache: EmbeddingRecoveryCache,
    ) -> None:
        self.sessions, self.store, self.writer, self.reader = session_factory, store, writer, reader
        self.coordinator, self.publication, self.profile, self.cache = (
            coordinator,
            publication,
            profile,
            cache,
        )

    async def run_revision(self, operation_id: UUID) -> None:
        await self._run(operation_id, metadata=False)

    async def run_metadata(self, operation_id: UUID) -> None:
        await self._run(operation_id, metadata=True)

    async def _run(self, operation_id: UUID, *, metadata: bool) -> None:
        async with crud.operation_claim(self.sessions, operation_id) as acquired:
            if not acquired:
                return
            for _ in range(8):
                async with self.sessions() as session:
                    operation = await session.get(KnowledgeMutation, operation_id)
                    if operation is None:
                        return
                    terminal = operation.state not in {"queued", "running"}
                    scope = operation.command_json.get("scope")
                if scope not in (
                    {"document_patch", "document_batch"} if metadata else {"chunk_revision"}
                ):
                    return
                if terminal:
                    await self._cleanup(operation_id)
                    return
                attempt_id = operation.candidate_canonical_id
                try:
                    if metadata:
                        pending = await self.coordinator.prepare_membership(
                            operation_id=operation_id, profile=self.profile
                        )
                    else:
                        prepared = await self._prepare(operation_id)
                        if prepared is None:
                            return
                        attempt_id = prepared.candidate_id
                        await self._persist(prepared)
                        pending = await self.coordinator.prepare(
                            operation_id=operation_id,
                            source_revision_id=prepared.manifest.source_revision_id,
                            canonical_revision_id=prepared.candidate_id,
                            profile=self.profile,
                        )
                    coverage = await self.coordinator.index(
                        operation_id=operation_id, manifest=pending
                    )
                    final = await self.coordinator.mark_ready(
                        operation_id=operation_id, manifest=pending, coverage=coverage
                    )
                    await self._publish(operation_id, final)
                    await self._cleanup(operation_id)
                    return
                except (GenerationConflict, CatalogConflict):
                    async with self.sessions() as session:
                        current = await session.get(KnowledgeMutation, operation_id)
                        if (
                            current is None
                            or current.state not in {"queued", "running"}
                            or current.candidate_canonical_id != attempt_id
                        ):
                            return
                    # G refreezes the full map; _prepare also rebases changed parents.
                    continue
                except OperationCheckpointConflict:
                    return
                except KnowledgeRevisionConflict:
                    await self._fail(operation_id, "conflict", None)
                    return
                except QdrantIntegrationError as error:
                    await self._fail(operation_id, "failed", error.category)
                    return
                except (
                    ArtifactStoreError,
                    OSError,
                    ValueError,
                    KeyError,
                    TypeError,
                    GenerationNotReady,
                ):
                    await self._fail(
                        operation_id, "failed", KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED
                    )
                    return
                except Exception:  # noqa: BLE001 - persist a safe terminal boundary without external details.
                    await self._fail(
                        operation_id, "failed", KnowledgeErrorCategory.COVERAGE_INCOMPLETE
                    )
                    return
            await self._fail(operation_id, "conflict", None)

    async def _prepare(self, operation_id: UUID) -> PreparedRevision | None:
        # The one physical claim excludes admission/recovery across reserve and write.
        async with self.sessions() as session:
            snapshot = await session.get(KnowledgeMutation, operation_id)
            if snapshot is None or snapshot.command_json.get("scope") != "chunk_revision":
                raise OperationCheckpointConflict("not a content operation")
        command = read_mutation_command(self.store, snapshot, allow_pending=True)
        async with self.sessions.begin() as session:
            await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
            loaded = await load_operation_checkpoint(session, operation_id, for_update=True)
            operation = loaded.operation
            if (
                not isinstance(operation, KnowledgeMutation)
                or operation.command_json.get("scope") != "chunk_revision"
                or operation.command_json != snapshot.command_json
                or operation.command_sha256 != snapshot.command_sha256
            ):
                raise OperationCheckpointConflict("not a content operation")
            if operation.command_json.get("ready") is not True:
                operation.command_json = {**operation.command_json, "ready": True}
            require_processable_operation(loaded)
            base = await session.get(
                KnowledgeBase, operation.knowledge_base_id, with_for_update=True
            )
            document = await session.get(
                KnowledgeDocument, operation.document_id, with_for_update=True
            )
            if (
                base is None
                or base.state != "active"
                or document is None
                or document.state not in {"active", "processing", "failed"}
            ):
                raise KnowledgeRevisionConflict()
            parent = await crud.current_canonical(session, document.id)
            if parent is None:
                raise KnowledgeRevisionConflict()
            previous_parent = (operation.result_json or {}).get("baseCanonicalId")
            candidate_id = operation.candidate_canonical_id
            if candidate_id is None:
                raise OperationCheckpointConflict("candidate reservation unavailable")
            if previous_parent is not None and previous_parent != str(parent.id):
                checkpoint = loaded.checkpoint
                history = tuple(dict.fromkeys((*checkpoint.candidate_history, candidate_id)))
                candidate_id = uuid4()
                operation.candidate_canonical_id = candidate_id
                write_operation_checkpoint(
                    operation,
                    checkpoint.model_copy(
                        update={
                            "candidate_canonical_id": candidate_id,
                            "candidate_history": history,
                            "artifacts": (),
                        }
                    ),
                )
            operation.state = "running"
            operation.result_json = {
                **(operation.result_json or {}),
                "baseCanonicalId": str(parent.id),
            }
            candidate = await session.get(CanonicalRevision, candidate_id)
        # Full canonical/body reads and materialization hold no SQL row locks.
        if candidate is not None:
            manifest = await self.reader.load_manifest(candidate)
            if (
                manifest.parent_canonical_revision_id != parent.id
                or manifest.mutation_id != operation_id
            ):
                raise KnowledgeRevisionConflict()
            return PreparedRevision(operation_id, candidate_id, parent, manifest)
        parent_manifest = await self.reader.load_manifest(parent)
        bodies = tuple(self.reader.read_body(record) for record in parent_manifest.blocks)
        rows = tuple(
            body_view(body, document_id=operation.document_id, ordinal=i)
            for i, body in enumerate(bodies)
        )
        try:
            revised, outcomes = apply_chunk_command(
                rows, command, allow_partial=len(command.targets) > 1
            )
        except KnowledgeRevisionConflict:
            targets = (
                (command.patch.chunk_id,)
                if command.patch
                else (command.create.chunk_id,)
                if command.create
                else tuple(t.chunk_id for t in command.targets)
            )
            outcomes = tuple(
                KnowledgeOperationItem(target_id=t, state="conflict", reason="revision_conflict")
                for t in targets
            )
            revised = rows
        async with self.sessions.begin() as session:
            loaded = await load_operation_checkpoint(session, operation_id, for_update=True)
            require_processable_operation(loaded)
            current_operation = loaded.operation
            if (
                not isinstance(current_operation, KnowledgeMutation)
                or current_operation.candidate_canonical_id != candidate_id
            ):
                raise OperationCheckpointConflict("candidate changed")
            current_operation.result_json = {
                **(current_operation.result_json or {}),
                "items": [i.model_dump(mode="json") for i in outcomes],
            }
            if not any(item.state == "applied" for item in outcomes):
                current_operation.state = _terminal_state(outcomes)
                current_operation.result_json = {
                    **current_operation.result_json,
                    "publishedVersionId": str(parent.id),
                }
                return None
        previous = {body.block.block_id: body for body in bodies}
        previous_rows = {row.chunk_id: row for row in rows}
        assets = tuple(
            _reference(a)
            for a in parent_manifest.artifacts
            if a.relative_path.split("/", 1)[0] in {"source", "mineru", "derived"}
        )
        manual_assets = await self._manual_assets(operation, revised, previous, assets)
        assets = tuple(dict.fromkeys((*assets, *manual_assets.values())))
        manual_visuals = {
            row.chunk_id: tuple(
                AssetReference(
                    relative_path=str(manual_assets[asset].relative_path),
                    size_bytes=manual_assets[asset].size_bytes,
                    sha256=manual_assets[asset].sha256,
                )
                for asset in getattr(row.content, "asset_ids", ())
            )
            for row in revised
            if row.chunk_id not in previous
        }
        declared: tuple[SourceLocation, ...] = ()
        if command.create and command.create.source_links:
            async with self.sessions() as session:
                declared = await validate_source_links(
                    session,
                    parent_manifest,
                    command.create.source_links,
                    store=self.store,
                )
        revised_bodies = tuple(
            previous[row.chunk_id]
            if previous_rows.get(row.chunk_id) == row
            else canonical_from_content(
                block_id=row.chunk_id,
                content=row.content.model_copy(update={"asset_ids": ()})
                if row.chunk_id not in previous and hasattr(row.content, "asset_ids")
                else row.content,
                prior=previous.get(row.chunk_id),
                enabled=row.enabled,
                deleted=row.deleted,
                revision=row.revision,
                mutation_id=operation_id,
                prior_canonical_revision_id=parent.id if row.chunk_id in previous else None,
                verified_asset_refs=manual_visuals.get(row.chunk_id),
                replacement_visual=manual_visuals[row.chunk_id][0]
                if manual_visuals.get(row.chunk_id)
                else None,
                declared_locations=declared if row.chunk_id not in previous else None,
            )
            for row in revised
        )
        revised_bodies = tuple(
            body.model_copy(
                update={
                    "block": body.block.model_copy(
                        update={
                            "reading_order": row.ordinal,
                        }
                    )
                }
            )
            if row.chunk_id not in previous
            else body
            for row, body in zip(revised, revised_bodies, strict=True)
        )
        # The final observation includes every owner in one SQL snapshot. Start
        # the synchronous effect before awaiting this read session's cleanup.
        async with self.sessions() as session:
            await self._require_current_candidate(session, operation_id, candidate_id)
            manifest = self.writer.materialize(
                operation_id=operation_id,
                canonical_revision_id=candidate_id,
                source_revision_id=parent.source_revision_id,
                source_reference=_reference(parent_manifest.source),
                parser_version=parent.parser_version,
                normalizer_version=parent.normalizer_version,
                chunking=parent_manifest.chunking,
                enrichment=parent_manifest.enrichment,
                compilation=parent_manifest.compilation,
                inventory=parent_manifest.inventory,
                blocks=revised_bodies,
                assets=assets,
                parent_canonical_revision_id=parent.id,
                current_mutation_id=operation_id,
            )
        return PreparedRevision(operation_id, candidate_id, parent, manifest)

    async def _manual_assets(
        self,
        operation: KnowledgeMutation,
        rows: tuple[RevisionChunk, ...],
        previous: dict[UUID, CanonicalBody],
        assets: tuple[ArtifactReference, ...],
    ) -> dict[UUID, ArtifactReference]:
        needed = {
            asset
            for row in rows
            if row.chunk_id not in previous
            for asset in getattr(row.content, "asset_ids", ())
        }
        available = {
            asset_uuid(operation.document_id, str(ref.relative_path)): ref for ref in assets
        }
        if needed - available.keys():
            async with self.sessions() as session:
                intakes = (
                    await session.scalars(
                        select(KnowledgeMutation).where(
                            KnowledgeMutation.knowledge_base_id == operation.knowledge_base_id,
                            KnowledgeMutation.document_id == operation.document_id,
                            KnowledgeMutation.command_json["scope"].as_string() == "image_intake",
                            KnowledgeMutation.state == "applied",
                        )
                    )
                ).all()
            for intake in intakes:
                result = intake.result_json or {}
                value = result.get("asset", {}).get("assetId")
                if value is None or UUID(value) not in needed:
                    continue
                ids = ArtifactIds(operation.knowledge_base_id, operation.document_id, intake.id)
                records = _read_manifest(
                    self.store, ids, "artifacts.json", result["manifestSha256"]
                )
                for record in records:
                    asset = asset_uuid(operation.document_id, str(record.relative_path))
                    if asset in needed:
                        if record.media_type != "image/png" or (
                            record.sha256,
                            record.size_bytes,
                        ) != (result["asset"]["sha256"], result["asset"]["sizeBytes"]):
                            raise ValueError("manual asset receipt mismatch")
                        ref = self.store.reference(ids, record)
                        with self.store.open_verified(ref) as stream:
                            stream.read(1)
                        available[asset] = ref
        if needed - available.keys():
            raise ValueError("manual asset binding unavailable")
        return {asset: available[asset] for asset in needed}

    async def _persist(self, prepared: PreparedRevision) -> None:
        async with self.sessions.begin() as session:
            await self._require_current_candidate(
                session, prepared.operation_id, prepared.candidate_id
            )
            await self.writer.persist(session, manifest=prepared.manifest)
            loaded = await load_operation_checkpoint(
                session, prepared.operation_id, for_update=True
            )
            require_processable_operation(loaded)
            if loaded.operation.candidate_canonical_id != prepared.candidate_id:
                raise OperationCheckpointConflict("candidate changed")
            write_operation_checkpoint(
                loaded.operation,
                loaded.checkpoint.model_copy(
                    update={
                        "source_revision_id": prepared.manifest.source_revision_id,
                        "artifacts": (
                            CheckpointArtifact(
                                relative_path="manifests/canonical.json",
                                size_bytes=len(prepared.manifest.to_bytes()),
                                sha256=prepared.manifest.sha256,
                            ),
                        ),
                    }
                ),
            )

    async def _require_current_candidate(
        self, session: AsyncSession, operation_id: UUID, candidate_id: UUID
    ) -> None:
        row = (
            await session.execute(
                select(KnowledgeMutation, KnowledgeBase.state, KnowledgeDocument.state)
                .join(KnowledgeBase, KnowledgeBase.id == KnowledgeMutation.knowledge_base_id)
                .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeMutation.document_id)
                .where(
                    KnowledgeMutation.id == operation_id,
                    KnowledgeDocument.knowledge_base_id == KnowledgeBase.id,
                )
                .execution_options(populate_existing=True)
            )
        ).one_or_none()
        if row is None:
            raise OperationCheckpointConflict("operation scope unavailable before effect")
        operation, base_state, document_state = row
        if (
            operation.state not in {"queued", "running"}
            or operation.command_json.get("ready") is not True
            or operation.command_json.get("scope") != "chunk_revision"
            or operation.candidate_canonical_id != candidate_id
        ):
            raise OperationCheckpointConflict("candidate changed before effect")
        if base_state != "active" or document_state not in {"active", "processing", "failed"}:
            raise KnowledgeRevisionConflict()

    async def _publish(self, operation_id: UUID, manifest: GenerationManifest) -> None:
        async with self.sessions.begin() as session:
            loaded = await load_operation_checkpoint(session, operation_id)
            reservation = loaded.checkpoint.generation_reservation
            if reservation is None:
                raise OperationCheckpointConflict("generation reservation unavailable")
            # Publication owns lock order. Terminal state and receipt commit with switch.
            await self.publication.publish_generation_in_transaction(
                session,
                manifest,
                expected_catalog_revision=reservation.expected_catalog_revision,
                operation_id=operation_id,
            )
            loaded = await load_operation_checkpoint(session, operation_id, for_update=True)
            operation = loaded.operation
            if not isinstance(operation, KnowledgeMutation):
                raise OperationCheckpointConflict("mutation unavailable")
            items = tuple(
                KnowledgeOperationItem.model_validate(item)
                for item in (operation.result_json or {}).get("items", [])
            )
            operation.state, operation.error_category = _terminal_state(items), None
            operation.result_json = {
                **(operation.result_json or {}),
                "publishedVersionId": str(operation.candidate_canonical_id)
                if operation.candidate_canonical_id
                else None,
            }
            write_operation_checkpoint(
                operation, loaded.checkpoint.model_copy(update={"stage": IngestionStage.PUBLISHED})
            )

    async def run_rollback(self, operation_id: UUID) -> None:
        async with crud.operation_claim(self.sessions, operation_id) as acquired:
            if not acquired:
                return
            try:
                async with self.sessions() as session:
                    operation = await session.get(KnowledgeMutation, operation_id)
                    if (
                        operation is None
                        or operation.command_json.get("scope") != "generation_rollback"
                        or operation.state not in {"queued", "running"}
                    ):
                        return
                    intent = GenerationRollbackIntent.model_validate(operation.command_json)
                    generation = await session.get(IndexGeneration, intent.generation_id)
                    if generation is None:
                        raise GenerationNotReady("rollback generation unavailable")
                    manifest = GenerationManifest.model_validate(generation.manifest_json)
                await self.publication.rollback_generation(
                    manifest,
                    expected_catalog_revision=intent.expected_catalog_revision,
                    operation_id=operation_id,
                )
            except (CatalogConflict, GenerationConflict, GenerationNotReady):
                await self._fail(operation_id, "conflict", None)
            except (ArtifactStoreError, OSError, ValueError):
                await self._fail(
                    operation_id, "failed", KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED
                )

    async def _fail(
        self, operation_id: UUID, state: str, category: KnowledgeErrorCategory | None
    ) -> None:
        async with self.sessions.begin() as session:
            operation = await session.get(
                KnowledgeMutation, operation_id, with_for_update=True, populate_existing=True
            )
            if operation is not None and operation.state in {"queued", "running"}:
                operation.state, operation.error_category = state, category
                if operation.command_json.get("scope") == "chunk_revision":
                    if operation.candidate_canonical_id is not None:
                        await retire_projection(session, operation.candidate_canonical_id)
                    operation.result_json = {
                        **(operation.result_json or {}),
                        "items": [
                            {
                                **item,
                                "state": state,
                                "reason": category.value if category else "revision_conflict",
                            }
                            if item.get("state") == "applied"
                            else item
                            for item in (operation.result_json or {}).get("items", [])
                        ],
                    }

    async def _cleanup(self, operation_id: UUID) -> None:
        async with self.sessions() as session:
            loaded = await load_operation_checkpoint(session, operation_id)
        if loaded.checkpoint.publication_receipt is None:
            return
        reservations = (
            *loaded.checkpoint.generation_history,
            *(
                (loaded.checkpoint.generation_reservation,)
                if loaded.checkpoint.generation_reservation
                else ()
            ),
        )
        complete = True
        for reservation in reservations:
            for partition in reservation.partitions:
                for attempt in partition.attempts:
                    if (
                        attempt.cache_record is not None
                        and attempt.cache_record.operation_id == operation_id
                    ):
                        try:
                            self.cache.clear(attempt.cache_record)
                        except (ArtifactStoreError, OSError, ValueError):
                            complete = False
        if complete:
            async with self.sessions.begin() as session:
                operation = await session.get(KnowledgeMutation, operation_id, with_for_update=True)
                if operation is not None and operation.state in {"applied", "partial"}:
                    operation.result_json = {
                        **(operation.result_json or {}),
                        "cacheCleanupComplete": True,
                    }


def _reference(record: GenerationArtifact) -> ArtifactReference:
    return ArtifactReference(
        ArtifactIds(record.knowledge_base_id, record.document_id, record.version_id),
        PurePosixPath(record.relative_path),
        record.size_bytes,
        record.sha256,
    )
