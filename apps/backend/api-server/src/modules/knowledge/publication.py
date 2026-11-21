from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from pydantic import Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.artifacts.manifest import (
    GenerationArtifact,
    GenerationManifest,
    PrivateArtifactModel,
)
from src.modules.knowledge.artifacts.store import ArtifactStore
from src.modules.knowledge.indexing.profile import KnowledgeIndexProfile
from src.modules.knowledge.indexing.publication_events import (
    record_compilation_change,
    retire_projection,
)
from src.modules.knowledge.ingestion.checkpoints import (
    OperationCheckpoint,
    PublicationReceipt,
    load_operation_checkpoint,
    write_operation_checkpoint,
)
from src.modules.knowledge.management import command_hash
from src.modules.knowledge.models import (
    CanonicalRevision,
    GenerationCanonicalRevision,
    IndexGeneration,
    KnowledgeBase,
    KnowledgeDocument,
    KnowledgeGenerationCatalog,
    KnowledgeIndexProjection,
    KnowledgeMutation,
    SourceRevision,
)
from src.modules.knowledge.representation.builder import load_representation_manifest
from src.modules.knowledge.representation.canonical import CanonicalReader, _reference
from src.modules.knowledge.representation.types import RepresentationManifest


class CatalogConflict(RuntimeError):
    pass


class GenerationNotReady(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class PublishedGeneration:
    generation_id: UUID
    catalog_revision: int


class GenerationRollbackIntent(PrivateArtifactModel):
    """Explicit API-owner metadata command; manifest SHA binds the full target scope.

    Admit through the existing KnowledgeMutation idempotency owner using a real
    existing target document/base as owner. No new document/canonical is reserved.
    """

    scope: Literal["generation_rollback"] = "generation_rollback"
    generation_id: UUID
    manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_catalog_revision: int = Field(ge=0)
    high_water_mark: int = Field(ge=0)


class PublicationService:
    """Call the core before acquiring catalog/base/document/canonical locks.

    Complete filesystem verification precedes that lock order. Caller holds the
    original physical-session operation claim. Core never commits the session.
    """

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        store: ArtifactStore,
        *,
        verify_hybrid: bool = False,
    ) -> None:
        self.session_factory = session_factory
        self.store = store
        self.reader = CanonicalReader(session_factory, store)
        self.verify_hybrid = verify_hybrid

    async def _verify_assets(
        self, manifest: GenerationManifest, *, inherited: frozenset[UUID] = frozenset()
    ) -> None:
        manifest = GenerationManifest.model_validate(manifest.model_dump())
        required: list[GenerationArtifact] = []
        verified: set[GenerationArtifact] = set()
        scopes = set()
        async with self.session_factory() as session:
            for entry in manifest.canonical_revisions:
                if entry.canonical_revision_id in inherited:
                    continue
                canonical = await session.get(CanonicalRevision, entry.canonical_revision_id)
                source = await session.get(SourceRevision, entry.source_revision_id)
                if (
                    canonical is None
                    or source is None
                    or canonical.source_revision_id != source.id
                    or canonical.document_id != source.document_id
                ):
                    raise GenerationNotReady("generation canonical ownership mismatch")
                scope = (source.knowledge_base_id, source.document_id, canonical.id)
                if not any(
                    (m.knowledge_base_id, m.document_id, m.canonical_revision_id) == scope
                    for m in manifest.member_visibility
                ):
                    raise GenerationNotReady("generation visibility ownership mismatch")
                scopes.add(scope)
                full = await self.reader.load_manifest(canonical)
                required.extend(full.artifacts)
                canonical_ref = GenerationArtifact(
                    knowledge_base_id=scope[0],
                    document_id=scope[1],
                    version_id=scope[2],
                    relative_path="manifests/canonical.json",
                    sha256=full.sha256,
                    size_bytes=len(full.to_bytes()),
                )
                required.append(canonical_ref)
                verified.update(full.artifacts)
                verified.add(canonical_ref)
                if canonical.id not in manifest.indexed_canonical_revision_ids:
                    continue
                representation_ref = next(
                    (
                        a
                        for a in manifest.asset_refs
                        if (a.knowledge_base_id, a.document_id, a.version_id) == scope
                        and a.relative_path
                        == f"representations/{manifest.profile.sha256}/manifest.json"
                    ),
                    None,
                )
                if representation_ref is None or representation_ref.size_bytes > 8_000_000:
                    raise GenerationNotReady("representation manifest is unbound")

                def read_representation(
                    ref: GenerationArtifact = representation_ref,
                ) -> RepresentationManifest:
                    with self.store.open_verified(_reference(ref)) as stream:
                        data = stream.read(8_000_001)
                    result = load_representation_manifest(self.store, data)
                    if result.to_bytes() != data:
                        raise GenerationNotReady("representation manifest encoding mismatch")
                    return result

                representation = await asyncio.to_thread(read_representation)
                if (
                    representation.canonical_revision_id != canonical.id
                    or representation.source_revision_id != source.id
                    or representation.profile != manifest.profile
                ):
                    raise GenerationNotReady("representation scope mismatch")
                required.extend(representation.artifacts)
                verified.add(representation_ref)
                verified.update(
                    unit.content_reference
                    for unit in representation.units
                    if unit.representation_kind in {"text", "navigation"}
                )
        if not set(required) <= set(manifest.asset_refs):
            raise GenerationNotReady("generation asset closure incomplete")
        if any(
            a.relative_path.startswith("representations/")
            and a.version_id not in manifest.indexed_canonical_revision_ids
            for a in manifest.asset_refs
        ):
            raise GenerationNotReady("nonindexed member has representation assets")
        addresses = [
            (a.knowledge_base_id, a.document_id, a.version_id, a.relative_path.casefold())
            for a in manifest.asset_refs
        ]
        if len(addresses) != len(set(addresses)):
            raise GenerationNotReady("generation asset address duplicated")

        def verify() -> None:
            for artifact in manifest.asset_refs:
                if artifact.version_id in inherited:
                    continue
                if (
                    artifact.knowledge_base_id,
                    artifact.document_id,
                    artifact.version_id,
                ) not in scopes:
                    raise GenerationNotReady("asset escaped canonical ownership")
                if artifact not in verified:
                    with self.store.open_verified(_reference(artifact)):
                        pass

        await asyncio.to_thread(verify)

    @staticmethod
    async def _verify_inheritance(
        session: AsyncSession,
        manifest: GenerationManifest,
        inherited: frozenset[UUID],
        expected_catalog_revision: int,
    ) -> None:
        if not inherited:
            return
        catalog = await session.get(KnowledgeGenerationCatalog, 1)
        if catalog is None or catalog.revision != expected_catalog_revision:
            raise CatalogConflict("catalog changed before inherited asset verification")
        row = await session.get(IndexGeneration, catalog.current_generation_id)
        if row is None or row.state != "published":
            raise GenerationNotReady("inherited index receipt unavailable")
        parent = GenerationManifest.model_validate(row.manifest_json)
        if (
            parent.generation_id != row.id
            or parent.sha256 != row.manifest_sha256
            or parent.index_layout != manifest.index_layout
            or parent.profile != manifest.profile
        ):
            raise GenerationNotReady("inherited index receipt mismatch")
        eligible = set(manifest.indexed_canonical_revision_ids)
        if not inherited & eligible <= set(parent.indexed_canonical_revision_ids):
            raise GenerationNotReady("inherited revision was not indexed")
        before = {
            (entry.canonical_revision_id, entry.source_revision_id)
            for entry in parent.canonical_revisions
            if entry.canonical_revision_id in inherited
        }
        after = {
            (entry.canonical_revision_id, entry.source_revision_id)
            for entry in manifest.canonical_revisions
            if entry.canonical_revision_id in inherited
        }
        expected = {
            ref
            for ref in parent.asset_refs
            if ref.version_id in inherited
            and (ref.version_id in eligible or not ref.relative_path.startswith("representations/"))
        }
        actual = {ref for ref in manifest.asset_refs if ref.version_id in inherited}
        if (
            before != after
            or {canonical for canonical, _ in before} != inherited
            or actual != expected
        ):
            raise GenerationNotReady("inherited asset closure mismatch")

    async def publish_generation_in_transaction(
        self,
        session: AsyncSession,
        manifest: GenerationManifest,
        *,
        expected_catalog_revision: int,
        operation_id: UUID,
    ) -> PublishedGeneration:
        """Add caller's terminal state in this TX. Exact receipts never republish."""
        return await self._publish_in_transaction(
            session,
            manifest,
            expected_catalog_revision=expected_catalog_revision,
            operation_id=operation_id,
            rollback=False,
        )

    async def rollback_generation(
        self,
        manifest: GenerationManifest,
        *,
        expected_catalog_revision: int,
        operation_id: UUID,
    ) -> PublishedGeneration:
        """Execute only a separately admitted explicit rollback metadata operation."""
        async with self.session_factory.begin() as session:
            return await self.rollback_generation_in_transaction(
                session,
                manifest,
                expected_catalog_revision=expected_catalog_revision,
                operation_id=operation_id,
            )

    async def rollback_generation_in_transaction(
        self,
        session: AsyncSession,
        manifest: GenerationManifest,
        *,
        expected_catalog_revision: int,
        operation_id: UUID,
    ) -> PublishedGeneration:
        """Same-TX retained-generation rollback and terminal mutation receipt."""
        return await self._publish_in_transaction(
            session,
            manifest,
            expected_catalog_revision=expected_catalog_revision,
            operation_id=operation_id,
            rollback=True,
        )

    @staticmethod
    def _require_rollback_intent(
        loaded: OperationCheckpoint, manifest: GenerationManifest, expected_catalog_revision: int
    ) -> None:
        if manifest.index_layout is None:
            raise GenerationNotReady("rollback requires a document revision index")
        operation = loaded.operation
        if not isinstance(operation, KnowledgeMutation):
            raise GenerationNotReady("rollback requires a distinct mutation intent")
        try:
            intent = GenerationRollbackIntent.model_validate(operation.command_json)
        except ValueError:
            raise GenerationNotReady("rollback intent unavailable") from None
        if (
            command_hash(intent.model_dump(mode="json")) != operation.command_sha256
            or intent.generation_id != manifest.generation_id
            or intent.manifest_sha256 != manifest.sha256
            or intent.expected_catalog_revision != expected_catalog_revision
            or intent.high_water_mark != manifest.high_water_mark
        ):
            raise GenerationNotReady("rollback intent binding mismatch")
        if not any(
            a.knowledge_base_id == operation.knowledge_base_id
            and a.document_id == operation.document_id
            for a in manifest.asset_refs
        ):
            raise GenerationNotReady("rollback owner escaped target scope")

    async def _publish_in_transaction(
        self,
        session: AsyncSession,
        manifest: GenerationManifest,
        *,
        expected_catalog_revision: int,
        operation_id: UUID,
        rollback: bool,
    ) -> PublishedGeneration:
        intent_name: Literal["publish", "rollback"] = "rollback" if rollback else "publish"
        if not isinstance(operation_id, UUID):
            raise GenerationNotReady("publication operation identity required")
        early = await load_operation_checkpoint(session, operation_id)
        if rollback:
            self._require_rollback_intent(early, manifest, expected_catalog_revision)
        receipt = early.checkpoint.publication_receipt
        if receipt is not None:
            if (
                receipt.generation_id != manifest.generation_id
                or receipt.manifest_sha256 != manifest.sha256
                or receipt.intent != intent_name
            ):
                raise GenerationNotReady("publication receipt mismatch")
            return PublishedGeneration(receipt.generation_id, receipt.catalog_revision)
        reservation = early.checkpoint.generation_reservation
        inherited = (
            reservation.inherited_canonical_ids if not rollback and reservation else frozenset()
        )
        try:
            await self._verify_inheritance(session, manifest, inherited, expected_catalog_revision)
            if inherited:
                await self._verify_assets(manifest, inherited=inherited)
            else:
                await self._verify_assets(manifest)
        except (CatalogConflict, GenerationNotReady):
            raise
        except (OSError, RuntimeError, ValueError):
            raise GenerationNotReady("generation asset unavailable") from None
        catalog = await session.get(
            KnowledgeGenerationCatalog, 1, with_for_update=True, populate_existing=True
        )
        if catalog is None:
            raise CatalogConflict("catalog unavailable")
        loaded = await load_operation_checkpoint(session, operation_id, for_update=True)
        if rollback:
            self._require_rollback_intent(loaded, manifest, expected_catalog_revision)
        receipt = loaded.checkpoint.publication_receipt
        if receipt is not None:
            if (
                receipt.generation_id != manifest.generation_id
                or receipt.manifest_sha256 != manifest.sha256
                or receipt.intent != intent_name
            ):
                raise GenerationNotReady("publication receipt mismatch")
            return PublishedGeneration(receipt.generation_id, receipt.catalog_revision)
        if (
            catalog.revision != expected_catalog_revision
            or catalog.high_water_mark != manifest.high_water_mark
        ):
            raise CatalogConflict("catalog revision or mutation watermark changed")
        rows = (
            await session.execute(
                select(
                    GenerationCanonicalRevision.canonical_revision_id,
                    GenerationCanonicalRevision.source_revision_id,
                    GenerationCanonicalRevision.document_id,
                ).where(GenerationCanonicalRevision.generation_id == manifest.generation_id)
            )
        ).all()
        if {(c, s) for c, s, _ in rows} != {
            (e.canonical_revision_id, e.source_revision_id) for e in manifest.canonical_revisions
        }:
            raise GenerationNotReady("generation canonical mapping mismatch")
        if not rollback:
            from src.modules.knowledge.generation import assert_reservation_current

            reservation = loaded.checkpoint.generation_reservation
            if (
                reservation is None
                or reservation.ready_manifest_sha256 != manifest.sha256
                or reservation.expected_catalog_revision != expected_catalog_revision
            ):
                raise GenerationNotReady("operation ready reservation mismatch")
            await assert_reservation_current(session, loaded, reservation, lock_owners=True)
        else:
            if not isinstance(
                loaded.operation, KnowledgeMutation
            ) or loaded.operation.state not in {"queued", "running"}:
                raise GenerationNotReady("rollback operation is not active")
            canonicals = [
                (await session.get(CanonicalRevision, c), await session.get(SourceRevision, s))
                for c, s, _ in rows
            ]
            for base_id in sorted({s.knowledge_base_id for _, s in canonicals if s is not None}):
                base = await session.get(
                    KnowledgeBase, base_id, with_for_update=True, populate_existing=True
                )
                if base is None:
                    raise GenerationNotReady("generation base unavailable")
            for document_id in sorted({d for _, _, d in rows}):
                document = await session.get(
                    KnowledgeDocument, document_id, with_for_update=True, populate_existing=True
                )
                if document is None:
                    raise GenerationNotReady("generation document unavailable")
            for canonical_id, _, _ in sorted(rows):
                await session.get(
                    CanonicalRevision, canonical_id, with_for_update=True, populate_existing=True
                )
            from src.modules.knowledge.generation import capture_member_visibility
            from src.modules.knowledge.ingestion.checkpoints import FrozenCanonical

            frozen = []
            for canonical, source in canonicals:
                if canonical is None or source is None:
                    raise GenerationNotReady("generation member unavailable")
                frozen.append(
                    FrozenCanonical(
                        knowledge_base_id=source.knowledge_base_id,
                        document_id=canonical.document_id,
                        source_revision_id=source.id,
                        canonical_revision_id=canonical.id,
                        manifest_sha256=canonical.manifest_sha256,
                    )
                )
            try:
                current_visibility = await capture_member_visibility(session, tuple(frozen))
            except RuntimeError:
                raise GenerationNotReady("generation visibility journal unavailable") from None
            if {m.canonical_revision_id: m.visibility_key for m in current_visibility} != {
                m.canonical_revision_id: m.visibility_key for m in manifest.member_visibility
            }:
                raise GenerationNotReady("generation visibility no longer matches")
        generation = await session.get(
            IndexGeneration, manifest.generation_id, with_for_update=True
        )
        if (
            generation is None
            or generation.state != ("superseded" if rollback else "ready")
            or generation.manifest_sha256 != manifest.sha256
            or generation.manifest_json != manifest.model_dump(mode="json")
        ):
            raise GenerationNotReady("generation is not immutable ready state")
        previous_manifest = None
        if catalog.current_generation_id is not None:
            previous = await session.get(
                IndexGeneration, catalog.current_generation_id, with_for_update=True
            )
            if previous is None or previous.state != "published":
                raise GenerationNotReady("current generation invalid")
            if self.verify_hybrid:
                previous_manifest = GenerationManifest.model_validate(previous.manifest_json)
            previous.state = "superseded"
        if self.verify_hybrid:
            await self._commit_hybrid(session, operation_id, previous_manifest, manifest)
        generation.state = "published"
        catalog.current_generation_id = generation.id
        catalog.revision += 1
        receipt = PublicationReceipt(
            generation_id=generation.id,
            catalog_revision=catalog.revision,
            manifest_sha256=manifest.sha256,
            intent=intent_name,
        )
        write_operation_checkpoint(
            loaded.operation,
            loaded.checkpoint.model_copy(update={"publication_receipt": receipt}),
        )
        if rollback and isinstance(loaded.operation, KnowledgeMutation):
            loaded.operation.state = "applied"
        return PublishedGeneration(generation.id, catalog.revision)

    @staticmethod
    async def _commit_hybrid(
        session: AsyncSession,
        operation_id: UUID,
        before: GenerationManifest | None,
        after: GenerationManifest,
    ) -> None:
        def active(manifest: GenerationManifest | None) -> dict[UUID, tuple[UUID, UUID]]:
            if manifest is None:
                return {}
            versioned = {
                ref.version_id
                for ref in manifest.asset_refs
                if ref.relative_path == f"representations/{manifest.profile.sha256}/chunks.jsonl"
            }
            return {
                member.document_id: (member.knowledge_base_id, member.canonical_revision_id)
                for member in manifest.member_visibility
                if member.canonical_revision_id in versioned
            }

        old, new = active(before), active(after)
        # A row can be absent from the eligible generation after explicit
        # withdrawal, even though its original remains in the historic manifest.
        for document_id in sorted(old.keys() | new.keys()):
            entry = new.get(document_id) or old[document_id]
            base_id = entry[0]
            prior = old[document_id][1] if document_id in old else None
            canonical = new[document_id][1] if document_id in new else None
            if prior == canonical:
                continue
            document = await session.get(KnowledgeDocument, document_id, populate_existing=True)
            base = await session.get(KnowledgeBase, base_id, populate_existing=True)
            if document is None or base is None:
                raise GenerationNotReady("hybrid publication owner unavailable")
            if canonical is not None and document.withdrawn_revision_id != canonical:
                profile = KnowledgeIndexProfile.model_validate(base.index_profile)
                projection = await session.get(
                    KnowledgeIndexProjection,
                    (canonical, profile.encoding_id, document.metadata_revision),
                )
                if projection is None or not projection.confirmed or projection.cleanup_pending:
                    raise CatalogConflict(
                        "hybrid projection not confirmed for the current metadata and profile"
                    )
            if prior is not None and document.withdrawn_revision_id != prior:
                await retire_projection(session, prior)
            elif prior == document.withdrawn_revision_id:
                prior = None
            if canonical is not None:
                document.withdrawn_revision_id = None
            await record_compilation_change(
                session,
                operation_id,
                base_id=base_id,
                document_id=document_id,
                previous=prior,
                current=canonical,
            )
