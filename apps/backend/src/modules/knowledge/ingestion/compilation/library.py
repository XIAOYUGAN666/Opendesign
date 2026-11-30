from __future__ import annotations

import asyncio
import hashlib
from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, datetime
from io import BytesIO
from pathlib import PurePosixPath
from uuid import UUID, uuid5

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.artifacts.manifest import GenerationArtifact, generation_artifact
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore
from src.modules.knowledge.crud import operation_claim
from src.modules.knowledge.exceptions import (
    KnowledgeBaseNotFound,
    KnowledgeOperationNotFound,
    KnowledgeRevisionConflict,
)
from src.modules.knowledge.indexing.dense import DenseProvider, embed_points
from src.modules.knowledge.indexing.profile import KnowledgeIndexProfile
from src.modules.knowledge.indexing.projection import ProjectedPoint, embedding_text
from src.modules.knowledge.indexing.qdrant import KnowledgeQdrantIndex
from src.modules.knowledge.indexing.rebuild import IndexProfileCoordinator, RevisionToProject
from src.modules.knowledge.ingestion.compilation.library_products import (
    LibraryArtifactContent,
    LibraryPart,
    contributions,
    library_record_id,
    merge_parts,
)
from src.modules.knowledge.models import (
    CanonicalRevision,
    KnowledgeBase,
    KnowledgeCompilationChange,
    KnowledgeGenerationCatalog,
    KnowledgeLibraryArtifact,
    KnowledgeLibraryContribution,
    KnowledgeLibraryDependency,
)
from src.modules.knowledge.representation.builder import (
    read_compilation,
    read_representation_metadata,
)
from src.modules.knowledge.representation.canonical import _reference
from src.modules.knowledge.retrieval.profile import canonical_json_bytes


class LibraryPublisher:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        store: ArtifactStore,
        index: KnowledgeQdrantIndex,
        provider: DenseProvider,
    ) -> None:
        self.sessions = sessions
        self.store = store
        self.index = index
        self.provider = provider

    @staticmethod
    def _point(
        base_id: UUID, content: LibraryArtifactContent, profile: KnowledgeIndexProfile
    ) -> ProjectedPoint:
        sources = content.sources
        text = f"{content.title}\n{content.markdown}"
        return ProjectedPoint(
            id=content.version_id,
            payload={
                "knowledge_base_id": str(base_id),
                "kind": content.kind,
                "role": content.role,
                "scope": "library",
                "record_id": str(content.record_id),
                "artifact_version_id": str(content.version_id),
                "key": content.key,
                "title": content.title,
                "search_text": text,
                "source_revision_ids": sorted({str(item.source_revision_id) for item in sources}),
                "canonical_revision_ids": sorted(
                    {str(item.canonical_revision_id) for item in sources}
                ),
                "source_chunk_ids": sorted({str(item.chunk_id) for item in sources}),
                "source_document_ids": sorted({str(item.document_id) for item in sources}),
                "parent_id": str(content.parent_id) if content.parent_id else None,
                "from_id": str(content.from_id) if content.from_id else None,
                "to_id": str(content.to_id) if content.to_id else None,
                "category": content.category,
                "slug": content.slug,
                "date_precision": content.date_precision,
                "date_text": content.date_text,
                "date": f"{content.date_value.isoformat()}T00:00:00Z"
                if content.date_value
                else None,
                "encoding_id": profile.encoding_id,
                "dense_space_id": profile.dense_space_id,
            },
            embed_content=embedding_text(text)
            if content.role in {"document", "topic", "entity"}
            else None,
        )

    def _save(self, base_id: UUID, content: LibraryArtifactContent) -> GenerationArtifact:
        ids = ArtifactIds(base_id, base_id, content.version_id)
        data = canonical_json_bytes(content.model_dump(mode="json"))
        record = self.store.write_immutable(
            ids, PurePosixPath("derived/library.json"), BytesIO(data)
        )
        return generation_artifact(self.store.reference(ids, record))

    def read(self, artifact: KnowledgeLibraryArtifact) -> LibraryArtifactContent:
        ref = GenerationArtifact.model_validate(artifact.content)
        if (
            ref.knowledge_base_id != artifact.knowledge_base_id
            or ref.document_id != ref.knowledge_base_id
            or ref.version_id != artifact.id
            or ref.relative_path != "derived/library.json"
        ):
            raise ValueError("library artifact reference mismatch")
        with self.store.open_verified(_reference(ref)) as stream:
            content = LibraryArtifactContent.model_validate_json(stream.read())
        if content.version_id != artifact.id or content.key != artifact.key:
            raise ValueError("library artifact version mismatch")
        return content

    def _document_contributions(
        self,
        base_id: UUID,
        member: RevisionToProject,
    ) -> dict[str, LibraryPart]:
        with self.store.open_verified(_reference(member.manifest)) as stream:
            representation = read_representation_metadata(stream.read(8_000_001))
        if representation.compilation is None:
            return {}
        return contributions(
            base_id,
            member.document_id,
            member.title,
            read_compilation(self.store, representation.compilation),
        )

    async def run_pending(self) -> None:
        async with self.sessions() as session:
            bases = tuple(
                await session.scalars(
                    select(KnowledgeCompilationChange.knowledge_base_id)
                    .where(KnowledgeCompilationChange.processed_at.is_(None))
                    .distinct()
                    .limit(64)
                )
            )
        for base_id in bases:
            await self.run(base_id)
        await self.cleanup()

    async def run(self, base_id: UUID) -> None:
        async with operation_claim(
            self.sessions, uuid5(base_id, "library compilation")
        ) as acquired:
            if not acquired:
                return
            while await self._merge_batch(base_id):
                continue

    async def _merge_batch(self, base_id: UUID) -> bool:
        async with self.sessions() as session:
            events = tuple(
                await session.scalars(
                    select(KnowledgeCompilationChange)
                    .where(
                        KnowledgeCompilationChange.knowledge_base_id == base_id,
                        KnowledgeCompilationChange.processed_at.is_(None),
                    )
                    .order_by(KnowledgeCompilationChange.created_at, KnowledgeCompilationChange.id)
                    .limit(64)
                )
            )
            if not events:
                return False
            base = await session.get(KnowledgeBase, base_id)
            if base is None or base.state != "active":
                await session.execute(
                    update(KnowledgeCompilationChange)
                    .where(KnowledgeCompilationChange.id.in_({event.id for event in events}))
                    .values(processed_at=datetime.now(UTC))
                )
                await session.commit()
                return False
            profile = KnowledgeIndexProfile.model_validate(base.index_profile)
            members = await IndexProfileCoordinator.published_members(session, base_id)
            changed = {event.document_id for event in events}
            removed = tuple(
                await session.scalars(
                    select(KnowledgeLibraryContribution)
                    .join(
                        CanonicalRevision,
                        CanonicalRevision.id == KnowledgeLibraryContribution.canonical_revision_id,
                    )
                    .where(
                        KnowledgeLibraryContribution.knowledge_base_id == base_id,
                        CanonicalRevision.document_id.in_(changed),
                    )
                )
            )
        incoming: dict[UUID, dict[str, LibraryPart]] = {}
        affected = {row.key for row in removed}
        for member in members:
            if member.document_id in changed:
                replacement = await asyncio.to_thread(self._document_contributions, base_id, member)
                incoming[member.canonical_id] = replacement
                affected.update(replacement)
        parts: dict[str, list[LibraryPart]] = defaultdict(list)
        obsolete = {row.canonical_revision_id for row in removed}
        live = {member.canonical_id for member in members}
        async with self.sessions() as session:
            rows = await session.scalars(
                select(KnowledgeLibraryContribution)
                .where(
                    KnowledgeLibraryContribution.knowledge_base_id == base_id,
                    KnowledgeLibraryContribution.key.in_(affected),
                    KnowledgeLibraryContribution.canonical_revision_id.in_(live - obsolete),
                )
                .order_by(KnowledgeLibraryContribution.canonical_revision_id)
            )
            for row in rows:
                parts[row.key].append(LibraryPart.model_validate(row.payload))
        for replacement in incoming.values():
            for key, part in replacement.items():
                parts[key].append(part)
        batch_id = events[-1].id
        staged: list[UUID] = []
        try:
            for key in sorted(parts):
                payload = merge_parts(tuple(parts[key]))
                fingerprint = hashlib.sha256(
                    canonical_json_bytes(payload.model_dump(mode="json"))
                ).hexdigest()
                content = self._content(
                    base_id,
                    uuid5(batch_id, f"{profile.encoding_id}/{key}/{fingerprint}"),
                    (payload,),
                )
                if not content.sources:
                    continue
                staged.append(content.version_id)
                await self._stage(base_id, profile, content, origin="automatic")
            async with self.sessions.begin() as session:
                await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
                base = await session.get(KnowledgeBase, base_id, with_for_update=True)
                if (
                    base is None
                    or base.state != "active"
                    or KnowledgeIndexProfile.model_validate(base.index_profile) != profile
                ):
                    raise KnowledgeRevisionConflict()
                if members != await IndexProfileCoordinator.published_members(session, base_id):
                    raise KnowledgeRevisionConflict()
                await session.execute(
                    delete(KnowledgeLibraryContribution).where(
                        KnowledgeLibraryContribution.knowledge_base_id == base_id,
                        KnowledgeLibraryContribution.canonical_revision_id.in_(obsolete),
                    )
                )
                for canonical_id, replacement in incoming.items():
                    for key, part in replacement.items():
                        session.add(
                            KnowledgeLibraryContribution(
                                canonical_revision_id=canonical_id,
                                knowledge_base_id=base_id,
                                key=key,
                                payload=part.model_dump(mode="json"),
                            )
                        )
                await self._activate(session, base_id, affected, staged)
                await session.execute(
                    update(KnowledgeCompilationChange)
                    .where(KnowledgeCompilationChange.id.in_({event.id for event in events}))
                    .values(processed_at=datetime.now(UTC))
                )
            return True
        except KnowledgeRevisionConflict:
            await self._retire(staged)
            return False
        except Exception:
            await self._retire(staged)
            raise

    @staticmethod
    def _content(
        base_id: UUID, version: UUID, parts: Iterable[LibraryPart]
    ) -> LibraryArtifactContent:
        part = merge_parts(tuple(parts))
        return LibraryArtifactContent(
            **part.model_dump(),
            version_id=version,
            record_id=library_record_id(base_id, part.key),
        )

    async def _stage(
        self,
        base_id: UUID,
        profile: KnowledgeIndexProfile,
        content: LibraryArtifactContent,
        *,
        origin: str,
        note: str | None = None,
    ) -> None:
        reference = await asyncio.to_thread(self._save, base_id, content)
        async with self.sessions.begin() as session:
            await session.execute(
                insert(KnowledgeLibraryArtifact)
                .values(
                    id=content.version_id,
                    knowledge_base_id=base_id,
                    key=content.key,
                    kind=content.kind,
                    title=content.title,
                    slug=content.slug,
                    origin=origin,
                    note=note,
                    content=reference.model_dump(mode="json"),
                    collection=profile.collection,
                    encoding_id=profile.encoding_id,
                    active=False,
                )
                .on_conflict_do_nothing()
            )
            existing = await session.get(
                KnowledgeLibraryArtifact, content.version_id, with_for_update=True
            )
            if existing is None:
                raise KnowledgeRevisionConflict()
            existing.cleanup_pending = False
            scopes = {
                (source.canonical_revision_id, source.source_revision_id)
                for source in content.sources
            }
            for canonical, source in scopes:
                await session.execute(
                    insert(KnowledgeLibraryDependency)
                    .values(
                        artifact_id=content.version_id,
                        canonical_revision_id=canonical,
                        source_revision_id=source,
                    )
                    .on_conflict_do_nothing()
                )
        (point,) = await embed_points(
            self.provider, profile.encoding, (self._point(base_id, content, profile),)
        )
        await self.index.put(profile, (point,))

    @staticmethod
    async def _activate(
        session: AsyncSession,
        base_id: UUID,
        keys: set[str],
        staged: list[UUID],
    ) -> None:
        history = tuple(
            await session.scalars(
                select(KnowledgeLibraryArtifact)
                .where(
                    KnowledgeLibraryArtifact.knowledge_base_id == base_id,
                    KnowledgeLibraryArtifact.key.in_(keys),
                    KnowledgeLibraryArtifact.id.not_in(staged),
                    KnowledgeLibraryArtifact.published_at.is_not(None),
                )
                .order_by(
                    KnowledgeLibraryArtifact.created_at.desc(), KnowledgeLibraryArtifact.id.desc()
                )
            )
        )
        latest: dict[str, UUID] = {}
        for old in history:
            latest.setdefault(old.key, old.id)
            if old.active:
                old.active, old.cleanup_pending = False, True
        await session.flush()
        for version_id in staged:
            item = await session.get(KnowledgeLibraryArtifact, version_id)
            assert item is not None
            item.previous_id = latest.get(item.key)
            item.active, item.cleanup_pending = True, False
            item.published_at = datetime.now(UTC)

    async def _retire(self, staged: list[UUID]) -> None:
        async with self.sessions.begin() as session:
            await session.execute(
                update(KnowledgeLibraryArtifact)
                .where(
                    KnowledgeLibraryArtifact.id.in_(staged),
                    KnowledgeLibraryArtifact.active.is_(False),
                )
                .values(cleanup_pending=True)
            )

    async def cleanup(self) -> None:
        async with self.sessions.begin() as session:
            rows = await session.scalars(
                select(KnowledgeLibraryArtifact)
                .where(
                    KnowledgeLibraryArtifact.active.is_(False),
                    KnowledgeLibraryArtifact.cleanup_pending.is_(True),
                )
                .with_for_update(skip_locked=True)
                .limit(64)
            )
            for item in rows:
                await self.index.remove_points(item.collection, (str(item.id),))
                item.cleanup_pending = False

    async def manual_publish(
        self,
        base_id: UUID,
        from_id: UUID,
        idempotency_key: UUID,
        markdown: str,
        note: str,
    ) -> UUID:
        async with operation_claim(
            self.sessions, uuid5(base_id, "library compilation")
        ) as acquired:
            if not acquired:
                raise KnowledgeRevisionConflict()
            return await self._manual_publish(base_id, from_id, idempotency_key, markdown, note)

    async def _manual_publish(
        self,
        base_id: UUID,
        from_id: UUID,
        idempotency_key: UUID,
        markdown: str,
        note: str,
    ) -> UUID:
        version = uuid5(base_id, f"wiki-edit/{idempotency_key}")
        try:
            async with self.sessions() as session:
                base = await session.get(KnowledgeBase, base_id)
                if base is None or base.state != "active":
                    raise KnowledgeBaseNotFound()
                prior = await session.get(KnowledgeLibraryArtifact, from_id)
                if prior is None or prior.knowledge_base_id != base_id or prior.kind != "wiki":
                    raise KnowledgeOperationNotFound()
                saved = await session.get(KnowledgeLibraryArtifact, version)
                if saved is not None and saved.previous_id == from_id:
                    content = await asyncio.to_thread(self.read, saved)
                    if content.edited_markdown != markdown or saved.note != note:
                        raise KnowledgeRevisionConflict()
                    return version
                if not prior.active:
                    raise KnowledgeRevisionConflict()
                content = await asyncio.to_thread(self.read, prior)
                changed = content.model_copy(
                    update={"version_id": version, "edited_markdown": markdown}
                )
                profile = KnowledgeIndexProfile.model_validate(base.index_profile)
            await self._stage(base_id, profile, changed, origin="manual", note=note)
            async with self.sessions.begin() as session:
                await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
                prior = await session.get(KnowledgeLibraryArtifact, from_id, with_for_update=True)
                base = await session.get(KnowledgeBase, base_id, with_for_update=True)
                if (
                    prior is None
                    or not prior.active
                    or base is None
                    or KnowledgeIndexProfile.model_validate(base.index_profile) != profile
                ):
                    raise KnowledgeRevisionConflict()
                await self._activate(session, base_id, {prior.key}, [version])
            return version
        except Exception:
            await self._retire([version])
            raise
