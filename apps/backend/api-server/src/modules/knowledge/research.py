"""Business API owner of the immutable research view and current eligibility checks."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from pydantic import Field
from sqlalchemy import delete, select, text, union
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.infrastructure.auth.principals import Principal
from src.modules.common.exceptions import ApiAuthorizationDenied
from src.modules.knowledge.artifacts.manifest import GenerationManifest, PrivateArtifactModel
from src.modules.knowledge.artifacts.store import ArtifactStore, ArtifactStoreError
from src.modules.knowledge.exceptions import KnowledgeSearchFailure
from src.modules.knowledge.indexing.profile import KnowledgeIndexProfile
from src.modules.knowledge.ingestion.compilation import CompilationKind
from src.modules.knowledge.integrations.qdrant import REVISION_COLLECTION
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
    KnowledgeLibraryArtifact,
    KnowledgeLibraryDependency,
    KnowledgeMutation,
    KnowledgeResearchLease,
    SourceRevision,
)
from src.modules.knowledge.representation.canonical import CanonicalReader
from src.modules.knowledge.retrieval.contracts import (
    EvidenceLocator,
    EvidenceValidity,
    KnowledgeSearchScope,
    PublicationSnapshotView,
    PublishedDocumentEntry,
    PublishedDocumentsPage,
    PublishedDocumentsRequest,
    PublishedIndexView,
    PublishedLibraryArtifactView,
    PublishedLibraryIndexView,
    PublishedRevisionView,
    SafeSearchCorrelation,
)

_ELIGIBLE_DOCUMENT_STATES = ("active", "processing", "failed")


class ResearchMember(PrivateArtifactModel):
    knowledge_base_id: UUID
    document_id: UUID
    source_revision_id: UUID
    canonical_revision_id: UUID
    document_revision: int = Field(ge=1)
    metadata_revision: int | None = None
    artifact_kinds: tuple[CompilationKind, ...] = ()


class ResearchContext(PrivateArtifactModel):
    id: UUID
    correlation: SafeSearchCorrelation
    scope: KnowledgeSearchScope
    catalog_revision: int = Field(ge=0)
    generation_id: UUID | None
    generation_sha256: str | None
    profile_sha256: str | None
    base_ids: tuple[UUID, ...]
    members: tuple[ResearchMember, ...]
    libraries: tuple[PublishedLibraryIndexView, ...] = ()
    artifacts: tuple[PublishedLibraryArtifactView, ...] = ()
    expires_at: datetime


class ResearchService:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        store: ArtifactStore,
        *,
        clock: Callable[[], datetime] | None = None,
        ttl: timedelta = timedelta(minutes=10),
        renewal_grace: timedelta = timedelta(minutes=30),
        restore_watermark_floor: int = 0,
    ) -> None:
        if not timedelta(seconds=1) <= ttl <= timedelta(minutes=30):
            raise ValueError("invalid research context duration")
        if not timedelta(seconds=1) <= renewal_grace <= timedelta(hours=1):
            raise ValueError("invalid research renewal duration")
        if restore_watermark_floor < 0:
            raise ValueError("invalid restoration watermark")
        self._sessions = sessions
        self._reader = CanonicalReader(sessions, store)
        self._clock = clock or (lambda: datetime.now(UTC))
        self._ttl = ttl
        self._renewal_grace = renewal_grace
        self._restore_watermark_floor = restore_watermark_floor

    @staticmethod
    def _authorize(principal: Principal, correlation: SafeSearchCorrelation) -> None:
        if principal.name != "agent-internal":
            raise ApiAuthorizationDenied()
        if not (correlation.thread_id and correlation.run_id and correlation.task_tool_call_id):
            raise KnowledgeSearchFailure("knowledge_scope_invalid")

    @staticmethod
    async def _manifest(
        session: AsyncSession, generation_id: UUID, *, current: bool
    ) -> GenerationManifest:
        generation = await session.get(IndexGeneration, generation_id)
        if generation is None or generation.state not in (
            ("published",) if current else ("published", "superseded")
        ):
            raise KnowledgeSearchFailure("research_context_stale")
        try:
            manifest = GenerationManifest.model_validate(generation.manifest_json)
            if (
                manifest.generation_id != generation_id
                or manifest.sha256 != generation.manifest_sha256
            ):
                raise ValueError("generation identity mismatch")
        except ValueError:
            raise KnowledgeSearchFailure("artifact_unavailable") from None
        if manifest.index_layout is None:
            raise KnowledgeSearchFailure(
                "retrieval_unavailable" if current else "research_context_stale"
            )
        return manifest

    async def _project(
        self, session: AsyncSession, scope: KnowledgeSearchScope
    ) -> tuple[
        KnowledgeGenerationCatalog,
        GenerationManifest | None,
        tuple[UUID, ...],
        tuple[ResearchMember, ...],
        tuple[PublishedLibraryIndexView, ...],
        tuple[PublishedLibraryArtifactView, ...],
    ]:
        catalog = await session.get(KnowledgeGenerationCatalog, 1)
        if catalog is None:
            raise KnowledgeSearchFailure("retrieval_unavailable")
        await self._verify_revocations(session, catalog.high_water_mark)
        bases = select(KnowledgeBase.id).where(KnowledgeBase.state == "active")
        if scope.kind == "selected":
            if not 1 <= len(scope.knowledge_base_ids) <= 64:
                raise KnowledgeSearchFailure("knowledge_scope_invalid")
            bases = bases.where(KnowledgeBase.id.in_(scope.knowledge_base_ids))
        base_ids = tuple(await session.scalars(bases.order_by(KnowledgeBase.id)))
        if catalog.current_generation_id is None:
            return catalog, None, base_ids, (), (), ()
        manifest = await self._manifest(session, catalog.current_generation_id, current=True)
        if manifest.high_water_mark > catalog.high_water_mark:
            raise KnowledgeSearchFailure("artifact_unavailable")
        membership = (
            await session.execute(
                select(
                    KnowledgeDocument.knowledge_base_id,
                    KnowledgeDocument.id,
                    GenerationCanonicalRevision.source_revision_id,
                    GenerationCanonicalRevision.canonical_revision_id,
                    KnowledgeDocument.revision,
                    KnowledgeDocument.enabled,
                    KnowledgeDocument.state,
                    KnowledgeDocument.metadata_revision,
                    KnowledgeDocument.withdrawn_revision_id,
                )
                .join(
                    GenerationCanonicalRevision,
                    GenerationCanonicalRevision.document_id == KnowledgeDocument.id,
                )
                .where(GenerationCanonicalRevision.generation_id == manifest.generation_id)
                .order_by(KnowledgeDocument.id)
            )
        ).all()
        expected_sources = {
            (row.source_revision_id, row.canonical_revision_id)
            for row in manifest.canonical_revisions
        }
        expected_owners = {
            (row.knowledge_base_id, row.document_id, row.canonical_revision_id)
            for row in manifest.member_visibility
        }
        if {(row[2], row[3]) for row in membership} != expected_sources or {
            (row[0], row[1], row[3]) for row in membership
        } != expected_owners:
            raise KnowledgeSearchFailure("artifact_unavailable")
        allowed = set(base_ids)
        indexed = set(manifest.indexed_canonical_revision_ids)
        profiles = await session.scalars(select(KnowledgeBase).where(KnowledgeBase.id.in_(allowed)))
        parsed_profiles = {
            base.id: KnowledgeIndexProfile.model_validate(base.index_profile) for base in profiles
        }
        eligible = tuple(
            row
            for row in membership
            if row[0] in allowed
            and row.enabled
            and row.state in _ELIGIBLE_DOCUMENT_STATES
            and row.canonical_revision_id in indexed
            and row.withdrawn_revision_id != row.canonical_revision_id
        )
        receipts = {
            (item.canonical_revision_id, item.encoding_id, item.metadata_revision): tuple(
                item.artifact_kinds
            )
            for item in (
                await session.execute(
                    select(
                        KnowledgeIndexProjection.canonical_revision_id,
                        KnowledgeIndexProjection.encoding_id,
                        KnowledgeIndexProjection.metadata_revision,
                        KnowledgeIndexProjection.artifact_kinds,
                    ).where(
                        KnowledgeIndexProjection.canonical_revision_id.in_(
                            {row.canonical_revision_id for row in eligible}
                        ),
                        KnowledgeIndexProjection.confirmed.is_(True),
                        KnowledgeIndexProjection.cleanup_pending.is_(False),
                    )
                )
            ).all()
        }
        members = tuple(
            ResearchMember(
                knowledge_base_id=base,
                document_id=document,
                source_revision_id=source,
                canonical_revision_id=canonical,
                document_revision=revision,
                metadata_revision=metadata_revision
                if (canonical, parsed_profiles[base].encoding_id, metadata_revision) in receipts
                else None,
                artifact_kinds=receipts.get(
                    (canonical, parsed_profiles[base].encoding_id, metadata_revision), ()
                ),
            )
            for base, document, source, canonical, revision, _enabled, _state, metadata_revision, _withdrawn in eligible
        )
        visible_bases = {
            member.knowledge_base_id for member in members if member.metadata_revision is not None
        }
        libraries = tuple(
            PublishedLibraryIndexView(
                knowledge_base_id=base,
                collection=profile.collection,
                encoding_id=profile.encoding_id,
                dense_space_id=profile.dense_space_id,
                profile=profile,
            )
            for base in sorted(visible_bases)
            for profile in (parsed_profiles[base],)
        )
        eligible_ids = {
            member.canonical_revision_id
            for member in members
            if member.metadata_revision is not None
        }
        artifact_rows = await session.scalars(
            select(KnowledgeLibraryArtifact)
            .where(
                KnowledgeLibraryArtifact.knowledge_base_id.in_(allowed),
                KnowledgeLibraryArtifact.active.is_(True),
                ~select(KnowledgeLibraryDependency.artifact_id)
                .where(
                    KnowledgeLibraryDependency.artifact_id == KnowledgeLibraryArtifact.id,
                    KnowledgeLibraryDependency.canonical_revision_id.not_in(eligible_ids),
                )
                .exists(),
            )
            .order_by(KnowledgeLibraryArtifact.id)
        )
        artifacts = tuple(
            PublishedLibraryArtifactView.model_validate(
                {
                    "knowledge_base_id": row.knowledge_base_id,
                    "version_id": row.id,
                    "kind": row.kind,
                    "collection": row.collection,
                    "encoding_id": row.encoding_id,
                }
            )
            for row in artifact_rows
        )
        return catalog, manifest, base_ids, members, libraries, artifacts

    async def _verify_revocations(self, session: AsyncSession, watermark: int) -> None:
        if watermark < self._restore_watermark_floor:
            raise KnowledgeSearchFailure("research_context_unavailable")
        if watermark == 0:
            return
        deletion = KnowledgeDeletionJob.checkpoint_json["highWaterMark"].astext
        membership = KnowledgeMutation.result_json["membership"]["high_water_mark"].astext
        facts = (
            await session.scalars(
                union(
                    select(deletion).where(deletion.is_not(None)),
                    select(membership).where(membership.is_not(None)),
                )
            )
        ).all()
        try:
            observed = {int(value) for value in facts if value is not None and len(value) <= 19}
        except ValueError:
            raise KnowledgeSearchFailure("research_context_unavailable") from None
        if (
            len(observed) != watermark
            or min(observed, default=0) != 1
            or max(observed, default=0) != watermark
        ):
            raise KnowledgeSearchFailure("research_context_unavailable")

    @staticmethod
    async def _snapshot_transaction(session: AsyncSession) -> None:
        await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))

    async def open(
        self,
        scope: KnowledgeSearchScope,
        correlation: SafeSearchCorrelation,
        *,
        principal: Principal,
    ) -> ResearchContext:
        context, _ = await self._open(scope, correlation, principal=principal)
        return context

    async def open_publication_snapshot(
        self,
        scope: KnowledgeSearchScope,
        correlation: SafeSearchCorrelation,
        *,
        principal: Principal,
    ) -> PublicationSnapshotView:
        context, manifest = await self._open(scope, correlation, principal=principal)
        return PublicationSnapshotView(
            id=context.id,
            expires_at=context.expires_at,
            catalog_revision=context.catalog_revision,
            knowledge_base_ids=context.base_ids,
            members=tuple(
                PublishedRevisionView(
                    knowledge_base_id=member.knowledge_base_id,
                    document_id=member.document_id,
                    source_revision_id=member.source_revision_id,
                    canonical_revision_id=member.canonical_revision_id,
                    metadata_revision=member.metadata_revision,
                    artifact_kinds=member.artifact_kinds,
                )
                for member in context.members
            ),
            index=PublishedIndexView(
                collection=REVISION_COLLECTION,
                generation_id=manifest.generation_id,
                profile_sha256=manifest.profile.sha256,
                profile=manifest.profile,
            )
            if manifest is not None
            else None,
            libraries=context.libraries,
            artifacts=context.artifacts,
        )

    async def _open(
        self,
        scope: KnowledgeSearchScope,
        correlation: SafeSearchCorrelation,
        *,
        principal: Principal,
    ) -> tuple[ResearchContext, GenerationManifest | None]:
        self._authorize(principal, correlation)
        await self.release_expired()
        now = self._clock()
        async with self._sessions.begin() as session:
            await self._snapshot_transaction(session)
            catalog, manifest, base_ids, members, libraries, artifacts = await self._project(
                session, scope
            )
            context = ResearchContext(
                id=uuid4(),
                correlation=correlation,
                scope=scope,
                catalog_revision=catalog.revision,
                generation_id=manifest.generation_id if manifest else None,
                generation_sha256=manifest.sha256 if manifest else None,
                profile_sha256=manifest.profile.sha256 if manifest else None,
                base_ids=base_ids,
                members=members,
                libraries=libraries,
                artifacts=artifacts,
                expires_at=now + self._ttl,
            )
            self._insert(session, context, principal)
        return context, manifest

    @staticmethod
    def _insert(session: AsyncSession, context: ResearchContext, principal: Principal) -> None:
        session.add(
            KnowledgeResearchLease(
                id=context.id,
                principal=principal.name,
                generation_id=context.generation_id,
                expires_at=context.expires_at,
                snapshot_json=context.model_dump(mode="json"),
            )
        )

    async def _current(
        self,
        session: AsyncSession,
        context_id: UUID,
        correlation: SafeSearchCorrelation,
        principal: Principal,
        *,
        allow_renewal: bool,
    ) -> ResearchContext:
        self._authorize(principal, correlation)
        row = await session.get(KnowledgeResearchLease, context_id)
        if row is None or row.principal != principal.name:
            raise KnowledgeSearchFailure("research_context_unavailable")
        try:
            context = ResearchContext.model_validate(row.snapshot_json)
        except ValueError:
            raise KnowledgeSearchFailure("research_context_unavailable") from None
        if (
            context.id != context_id
            or context.correlation != correlation
            or context.generation_id != row.generation_id
            or context.expires_at != row.expires_at
        ):
            raise KnowledgeSearchFailure("research_context_unavailable")
        deadline = context.expires_at + (self._renewal_grace if allow_renewal else timedelta())
        if self._clock() >= deadline:
            raise KnowledgeSearchFailure("research_context_expired")
        catalog, _manifest, base_ids, members, libraries, artifacts = await self._project(
            session, context.scope
        )
        if (
            catalog.revision < context.catalog_revision
            or base_ids != context.base_ids
            or members != context.members
            or libraries != context.libraries
            or artifacts != context.artifacts
        ):
            raise KnowledgeSearchFailure("research_context_stale")
        if context.generation_id is not None:
            pinned = await self._manifest(session, context.generation_id, current=False)
            if (
                pinned.sha256 != context.generation_sha256
                or pinned.profile.sha256 != context.profile_sha256
            ):
                raise KnowledgeSearchFailure("research_context_stale")
        return context

    async def load(
        self, context_id: UUID, correlation: SafeSearchCorrelation, *, principal: Principal
    ) -> ResearchContext:
        async with self._sessions.begin() as session:
            await self._snapshot_transaction(session)
            return await self._current(
                session, context_id, correlation, principal, allow_renewal=False
            )

    async def browse_documents(
        self,
        context_id: UUID,
        request: PublishedDocumentsRequest,
        *,
        principal: Principal,
    ) -> PublishedDocumentsPage:
        async with self._sessions.begin() as session:
            await self._snapshot_transaction(session)
            context = await self._current(
                session,
                context_id,
                request.correlation,
                principal,
                allow_renewal=False,
            )
            members = [
                member
                for member in context.members
                if member.metadata_revision is not None
                and (
                    request.knowledge_base_id is None
                    or member.knowledge_base_id == request.knowledge_base_id
                )
            ]
            page = members[request.offset : request.offset + request.limit]
            documents = await session.scalars(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.id.in_({member.document_id for member in page}),
                )
            )
            names = {doc.id: doc.display_name for doc in documents}
            return PublishedDocumentsPage(
                items=tuple(
                    PublishedDocumentEntry(
                        name=names[member.document_id],
                        knowledge_base_id=member.knowledge_base_id,
                        document_id=member.document_id,
                        source_revision_id=member.source_revision_id,
                        canonical_revision_id=member.canonical_revision_id,
                        metadata_revision=member.metadata_revision,
                    )
                    for member in page
                ),
                next_offset=request.offset + len(page)
                if request.offset + len(page) < len(members)
                else None,
            )

    async def validate(
        self,
        context_id: UUID,
        evidence: tuple[EvidenceLocator, ...],
        correlation: SafeSearchCorrelation,
        *,
        principal: Principal,
    ) -> EvidenceValidity:
        if len(evidence) > 256:
            raise KnowledgeSearchFailure("knowledge_scope_invalid")
        async with self._sessions.begin() as session:
            await self._snapshot_transaction(session)
            context = await self._current(
                session, context_id, correlation, principal, allow_renewal=True
            )
        if not await self._verified_evidence(context, evidence):
            return EvidenceValidity(status="unavailable")
        async with self._sessions.begin() as session:
            await self._snapshot_transaction(session)
            if evidence:
                await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
            context = await self._current(
                session, context_id, correlation, principal, allow_renewal=True
            )
            if context.expires_at <= self._clock():
                if not evidence:
                    raise KnowledgeSearchFailure("research_context_expired")
                context = context.model_copy(
                    update={"id": uuid4(), "expires_at": self._clock() + self._ttl}
                )
                self._insert(session, context, principal)
            if evidence:
                await session.execute(
                    insert(KnowledgeCitationRetention)
                    .values(
                        [
                            {"canonical_revision_id": identifier}
                            for identifier in {item.canonical_revision_id for item in evidence}
                        ]
                    )
                    .on_conflict_do_nothing()
                )
        return EvidenceValidity(
            status="valid", context_id=context.id, expires_at=context.expires_at
        )

    async def _verified_evidence(
        self, context: ResearchContext, evidence: tuple[EvidenceLocator, ...]
    ) -> bool:
        by_id = {item.canonical_revision_id: item for item in context.members}
        if any(item.canonical_revision_id not in by_id for item in evidence):
            return False
        try:
            async with self._sessions() as session:
                for canonical_id in {item.canonical_revision_id for item in evidence}:
                    canonical = await session.get(CanonicalRevision, canonical_id)
                    member = by_id[canonical_id]
                    if (
                        canonical is None
                        or canonical.document_id != member.document_id
                        or canonical.source_revision_id != member.source_revision_id
                    ):
                        return False
                    source = await session.get(SourceRevision, member.source_revision_id)
                    if (
                        source is None
                        or source.knowledge_base_id != member.knowledge_base_id
                        or source.document_id != member.document_id
                    ):
                        return False
                    manifest = await self._reader.load_read_manifest(canonical)
                    blocks = {block.block_id: block for block in manifest.blocks}
                    for locator in evidence:
                        if locator.canonical_revision_id != canonical_id:
                            continue
                        record = blocks.get(locator.block_id)
                        if record is None or record.location != locator.location:
                            return False
                        body = await asyncio.to_thread(self._reader.read_body, record)
                        if body.deleted or not body.enabled:
                            return False
        except (ArtifactStoreError, OSError, ValueError):
            return False
        return True

    async def release_expired(self) -> int:
        async with self._sessions.begin() as session:
            eligible = (
                select(KnowledgeResearchLease.id)
                .where(KnowledgeResearchLease.expires_at <= self._clock() - self._renewal_grace)
                .order_by(KnowledgeResearchLease.expires_at, KnowledgeResearchLease.id)
                .limit(256)
                .with_for_update(skip_locked=True)
            )
            expired = await session.scalars(
                delete(KnowledgeResearchLease)
                .where(KnowledgeResearchLease.id.in_(eligible))
                .returning(KnowledgeResearchLease.id)
            )
            return len(expired.all())
