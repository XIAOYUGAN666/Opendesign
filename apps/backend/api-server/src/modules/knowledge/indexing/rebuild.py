from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from pydantic import Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.artifacts.manifest import GenerationArtifact, GenerationManifest
from src.modules.knowledge.crud import operation_claim
from src.modules.knowledge.exceptions import (
    KnowledgeBaseNotFound,
    KnowledgeBaseNotWritable,
    KnowledgeMetadataInvalid,
    KnowledgeRevisionConflict,
)
from src.modules.knowledge.indexing.profile import KnowledgeIndexProfile
from src.modules.knowledge.indexing.stage import IndexProjectionStage
from src.modules.knowledge.ingestion.stages.enrich import EnrichmentPlan
from src.modules.knowledge.models import (
    CanonicalRevision,
    IndexGeneration,
    KnowledgeBase,
    KnowledgeDocument,
    KnowledgeGenerationCatalog,
    KnowledgeIndexProjection,
    KnowledgeProfileRebuild,
)
from src.modules.knowledge.representation.builder import read_representation_metadata
from src.modules.knowledge.representation.canonical import _reference
from src.modules.knowledge.representation.types import RepresentationManifest
from src.modules.knowledge.schemas import KnowledgeSchema


class IndexProfileView(KnowledgeSchema):
    active: KnowledgeIndexProfile
    requested: KnowledgeIndexProfile | None = None
    rebuild_id: UUID | None = None
    state: Literal["active", "queued", "running", "failed", "applied"] = "active"
    error: str | None = Field(default=None, max_length=40)


@dataclass(frozen=True, slots=True)
class RevisionToProject:
    canonical_id: UUID
    document_id: UUID
    metadata_revision: int
    title: str
    manual_metadata: dict[str, object]
    manifest: GenerationArtifact


class IndexProfileCoordinator:
    def __init__(
        self, sessions: async_sessionmaker[AsyncSession], stage: IndexProjectionStage
    ) -> None:
        self.sessions = sessions
        self.stage = stage

    async def read(self, base_id: UUID, job_id: UUID | None = None) -> IndexProfileView:
        async with self.sessions() as session:
            base = await session.get(KnowledgeBase, base_id)
            if base is None or base.state == "deleted":
                raise KnowledgeBaseNotFound()
            if job_id is None:
                job = await self._pending(session, base_id)
            else:
                job = await session.get(KnowledgeProfileRebuild, job_id)
                if job is None or job.knowledge_base_id != base_id:
                    raise KnowledgeBaseNotFound()
            return self._view(base, job)

    async def request(
        self,
        base_id: UUID,
        profile: KnowledgeIndexProfile,
        identifier: UUID,
    ) -> IndexProfileView:
        async with self.sessions.begin() as session:
            catalog = await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
            base = await session.get(KnowledgeBase, base_id, with_for_update=True)
            if base is None:
                raise KnowledgeBaseNotFound()
            if base.state != "active":
                raise KnowledgeBaseNotWritable(base_id)
            plan = EnrichmentPlan.model_validate(base.enrichment_plan)
            if (profile.vector_input == "questions" and not plan.questions.enabled) or (
                profile.vector_input == "summary" and not plan.summary.enabled
            ):
                raise KnowledgeMetadataInvalid()
            saved = await session.get(KnowledgeProfileRebuild, identifier)
            if saved is not None:
                if (
                    saved.knowledge_base_id != base_id
                    or KnowledgeIndexProfile.model_validate(saved.profile) != profile
                ):
                    raise KnowledgeRevisionConflict()
                return self._view(base, saved)
            pending = await self._pending(session, base_id)
            if pending is not None:
                raise KnowledgeRevisionConflict()
            active = KnowledgeIndexProfile.model_validate(base.index_profile)
            if catalog is None:
                raise KnowledgeRevisionConflict()
            if active.can_switch_without_rebuild(profile) or not await self.published_members(
                session, base_id
            ):
                if active != profile:
                    base.index_profile = profile.model_dump(mode="json")
                    catalog.revision += 1
                return self._view(base, None)
            job = KnowledgeProfileRebuild(
                id=identifier,
                knowledge_base_id=base_id,
                profile=profile.model_dump(mode="json"),
                state="queued",
            )
            session.add(job)
            return self._view(base, job)

    @staticmethod
    def _view(base: KnowledgeBase, job: KnowledgeProfileRebuild | None) -> IndexProfileView:
        active = KnowledgeIndexProfile.model_validate(base.index_profile)
        if job is None:
            return IndexProfileView(active=active)
        return IndexProfileView.model_validate(
            {
                "active": active,
                "requested": job.profile,
                "rebuild_id": job.id,
                "state": job.state,
                "error": job.error,
            }
        )

    @staticmethod
    async def _pending(session: AsyncSession, base_id: UUID) -> KnowledgeProfileRebuild | None:
        return (
            await session.scalars(
                select(KnowledgeProfileRebuild).where(
                    KnowledgeProfileRebuild.knowledge_base_id == base_id,
                    KnowledgeProfileRebuild.state.in_(("queued", "running")),
                )
            )
        ).one_or_none()

    @staticmethod
    async def published_members(
        session: AsyncSession, base_id: UUID, *, document_id: UUID | None = None
    ) -> tuple[RevisionToProject, ...]:
        current = await session.scalar(
            select(IndexGeneration.manifest_json)
            .join(
                KnowledgeGenerationCatalog,
                KnowledgeGenerationCatalog.current_generation_id == IndexGeneration.id,
            )
            .where(KnowledgeGenerationCatalog.id == 1, IndexGeneration.state == "published")
        )
        if current is None:
            return ()
        manifest = GenerationManifest.model_validate(current)
        indexed = set(manifest.indexed_canonical_revision_ids)
        refs = {
            ref.document_id: ref
            for ref in manifest.asset_refs
            if ref.knowledge_base_id == base_id
            and (document_id is None or ref.document_id == document_id)
            and ref.version_id in indexed
            and ref.relative_path == f"representations/{manifest.profile.sha256}/manifest.json"
        }
        if not refs:
            return ()
        docs = await session.scalars(
            select(KnowledgeDocument)
            .where(
                KnowledgeDocument.id.in_(refs),
                KnowledgeDocument.enabled.is_(True),
                KnowledgeDocument.state.in_(("active", "processing", "failed")),
            )
            .order_by(KnowledgeDocument.id)
        )
        return tuple(
            RevisionToProject(
                refs[doc.id].version_id,
                doc.id,
                doc.metadata_revision,
                doc.display_name,
                dict(doc.manual_metadata),
                refs[doc.id],
            )
            for doc in docs
            if doc.withdrawn_revision_id != refs[doc.id].version_id
        )

    async def run(self, identifier: UUID) -> None:
        async with operation_claim(self.sessions, identifier) as acquired:
            if not acquired:
                return
            try:
                await self._run(identifier)
            except Exception:  # noqa: BLE001 -- persist a safe failure without leaking provider details.
                async with self.sessions.begin() as session:
                    job = await session.get(
                        KnowledgeProfileRebuild, identifier, with_for_update=True
                    )
                    if job is not None and job.state in {"queued", "running"}:
                        job.state, job.error = "failed", "profile_reindex_failed"

    async def _run(self, identifier: UUID) -> None:
        async with self.sessions.begin() as session:
            job = await session.get(KnowledgeProfileRebuild, identifier, with_for_update=True)
            if job is None or job.state not in {"queued", "running"}:
                return
            job.state = "running"
            profile = KnowledgeIndexProfile.model_validate(job.profile)
            base_id = job.knowledge_base_id
        for _ in range(3):
            async with self.sessions() as session:
                base = await session.get(KnowledgeBase, base_id)
                if base is None or base.state != "active":
                    raise KnowledgeBaseNotWritable(base_id)
                plan = EnrichmentPlan.model_validate(base.enrichment_plan)
                members = await self.published_members(session, base_id)
            for member in members:
                async with self.sessions() as session:
                    revision = await session.get(CanonicalRevision, member.canonical_id)
                    if revision is None:
                        raise KnowledgeRevisionConflict()
                canonical = await self.stage.reader.load_manifest(revision)

                def prepared(ref: GenerationArtifact = member.manifest) -> RepresentationManifest:
                    with self.stage.store.open_verified(_reference(ref)) as stream:
                        return read_representation_metadata(stream.read(8_000_001))

                representations = await asyncio.to_thread(prepared)
                await self.stage.build(
                    canonical,
                    representations,
                    profile,
                    title=member.title,
                    metadata_revision=member.metadata_revision,
                    manual_metadata=member.manual_metadata,
                    metadata_fields=plan.metadata_fields,
                    operation_id=identifier,
                )
            async with self.sessions.begin() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
                base = await session.get(KnowledgeBase, base_id, with_for_update=True)
                job = await session.get(KnowledgeProfileRebuild, identifier, with_for_update=True)
                if (
                    catalog is None
                    or base is None
                    or base.state != "active"
                    or job is None
                    or job.state != "running"
                ):
                    raise KnowledgeRevisionConflict()
                if members != await self.published_members(
                    session, base_id
                ) or plan != EnrichmentPlan.model_validate(base.enrichment_plan):
                    continue
                base.index_profile = profile.model_dump(mode="json")
                catalog.revision += 1
                job.state = "applied"
                await session.execute(
                    update(KnowledgeIndexProjection)
                    .where(
                        KnowledgeIndexProjection.canonical_revision_id.in_(
                            {member.canonical_id for member in members}
                        ),
                        KnowledgeIndexProjection.encoding_id != profile.encoding_id,
                    )
                    .values(cleanup_pending=True)
                )
                return
        raise KnowledgeRevisionConflict()
