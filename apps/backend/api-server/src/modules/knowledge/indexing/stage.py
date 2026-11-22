from __future__ import annotations

import asyncio
from collections.abc import Generator
from itertools import batched
from uuid import UUID

from qdrant_client import models
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.artifacts.manifest import CanonicalManifest
from src.modules.knowledge.artifacts.store import ArtifactStore
from src.modules.knowledge.composition import RequestGuard
from src.modules.knowledge.crud import operation_claim
from src.modules.knowledge.indexing.dense import DenseProvider, embed_points
from src.modules.knowledge.indexing.profile import KnowledgeIndexProfile
from src.modules.knowledge.indexing.projection import (
    ProjectedPoint,
    project_chunk,
    project_compilation,
    project_metadata,
)
from src.modules.knowledge.indexing.qdrant import KnowledgeQdrantIndex
from src.modules.knowledge.ingestion.compilation.evidence import SourceScope
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunk
from src.modules.knowledge.ingestion.stages.enrich import MetadataField, MetadataValue
from src.modules.knowledge.models import (
    CanonicalRevision,
    GenerationCanonicalRevision,
    KnowledgeBase,
    KnowledgeDocument,
    KnowledgeGenerationCatalog,
    KnowledgeIndexProjection,
)
from src.modules.knowledge.representation.builder import read_compilation, read_enrichment_receipt
from src.modules.knowledge.representation.canonical import CanonicalReader, _reference
from src.modules.knowledge.representation.types import RepresentationManifest


def metadata_projection_values(
    fields: dict[str, MetadataField],
    automatic: dict[str, MetadataValue],
    manual: dict[str, object],
) -> dict[str, MetadataValue]:
    result = dict(automatic)
    for key, value in manual.items():
        if key in fields:
            try:
                result[key] = fields[key].normalize(value)
            except ValueError:
                continue
    return result


class IndexProjectionStage:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        store: ArtifactStore,
        reader: CanonicalReader,
        index: KnowledgeQdrantIndex,
        provider: DenseProvider,
    ) -> None:
        self.sessions = sessions
        self.store = store
        self.reader = reader
        self.index = index
        self.provider = provider

    async def build(
        self,
        canonical: CanonicalManifest,
        representations: RepresentationManifest,
        profile: KnowledgeIndexProfile,
        *,
        title: str,
        metadata_revision: int,
        manual_metadata: dict[str, object],
        metadata_fields: dict[str, MetadataField],
        guard: RequestGuard | None = None,
        operation_id: UUID | None = None,
    ) -> tuple[UUID, ...]:
        if representations.chunk_content is None:
            raise ValueError("hybrid indexing requires canonical chunks")
        if representations.canonical_revision_id != canonical.canonical_revision_id:
            raise ValueError("hybrid projection revision mismatch")
        artifact = canonical.source
        scope = SourceScope(
            artifact.knowledge_base_id,
            artifact.document_id,
            canonical.source_revision_id,
            canonical.canonical_revision_id,
        )
        identity = (scope.canonical_revision_id, profile.encoding_id, metadata_revision)
        async with self.sessions() as session:
            receipt = await session.get(KnowledgeIndexProjection, identity)
            if receipt is not None and receipt.confirmed and not receipt.cleanup_pending:
                return tuple(UUID(value) for value in receipt.point_ids)
        if receipt is not None and receipt.cleanup_pending:
            await self.cleanup_revision(scope.canonical_revision_id, owner=operation_id)
        points = self._project(
            scope,
            canonical,
            representations,
            profile,
            title,
            metadata_revision,
            manual_metadata,
            metadata_fields,
        )
        ids: list[UUID] = []
        batches = batched(points, 32)
        try:
            while True:
                read = asyncio.create_task(asyncio.to_thread(next, batches, ()))
                try:
                    batch = await asyncio.shield(read)
                except asyncio.CancelledError:
                    # The reader thread owns the open file until this batch settles.
                    await asyncio.gather(read, return_exceptions=True)
                    raise
                if not batch:
                    break
                if guard:
                    await guard()
                encoded = await embed_points(self.provider, profile.encoding, batch, guard=guard)
                if guard:
                    await guard()
                pending_ids = tuple(str(point.id) for point in encoded)
                await self._journal(identity, profile.collection, pending_ids, operation_id)
                ids.extend(await self.index.put(profile, encoded, guard=guard))
        except Exception:
            async with self.sessions.begin() as session:
                row = await session.get(KnowledgeIndexProjection, identity, with_for_update=True)
                if row is not None and not row.confirmed:
                    row.cleanup_pending = True
            raise
        finally:
            await asyncio.to_thread(points.close)
        if guard:
            await guard()
        async with self.sessions.begin() as session:
            row = await session.get(KnowledgeIndexProjection, identity, with_for_update=True)
            if row is None or row.cleanup_pending:
                raise ValueError("projection write was withdrawn")
            row.point_ids = [str(identifier) for identifier in ids]
            row.confirmed = True
            row.artifact_kinds = (
                [item.kind for item in canonical.compilation.templates]
                if canonical.compilation
                else []
            )
        return tuple(ids)

    async def _journal(
        self,
        identity: tuple[UUID, str, int],
        collection: str,
        ids: tuple[str, ...],
        operation_id: UUID | None,
    ) -> None:
        canonical_id, encoding_id, metadata_revision = identity
        async with self.sessions.begin() as session:
            await session.execute(
                insert(KnowledgeIndexProjection)
                .values(
                    canonical_revision_id=canonical_id,
                    encoding_id=encoding_id,
                    metadata_revision=metadata_revision,
                    collection=collection,
                    point_ids=[],
                    confirmed=False,
                    write_operation_id=operation_id,
                )
                .on_conflict_do_nothing()
            )
            row = await session.get(KnowledgeIndexProjection, identity, with_for_update=True)
            if row is None or row.cleanup_pending:
                raise ValueError("projection journal unavailable")
            if not row.confirmed:
                row.point_ids = list(dict.fromkeys((*row.point_ids, *ids)))

    async def cleanup_revision(self, canonical_id: UUID, *, owner: UUID | None = None) -> None:
        async with self.sessions.begin() as session:
            catalog = await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
            canonical = await session.get(CanonicalRevision, canonical_id)
            if catalog is None or canonical is None:
                return
            current = (
                await session.get(
                    GenerationCanonicalRevision, (catalog.current_generation_id, canonical_id)
                )
                if catalog.current_generation_id
                else None
            )
            document = await session.get(KnowledgeDocument, canonical.document_id)
            base = (
                await session.get(KnowledgeBase, document.knowledge_base_id) if document else None
            )
            active = None
            if (
                current is not None
                and base is not None
                and base.state == "active"
                and document is not None
                and document.enabled
                and document.state in ("active", "processing", "failed")
                and document.withdrawn_revision_id != canonical_id
            ):
                profile = KnowledgeIndexProfile.model_validate(base.index_profile)
                active = await session.get(
                    KnowledgeIndexProjection,
                    (canonical_id, profile.encoding_id, document.metadata_revision),
                )
            rows = await session.scalars(
                select(KnowledgeIndexProjection)
                .where(
                    KnowledgeIndexProjection.canonical_revision_id == canonical_id,
                    KnowledgeIndexProjection.cleanup_pending.is_(True),
                )
                .with_for_update()
            )
            keep = set(active.point_ids) if active is not None and active.confirmed else set()
            for row in rows:
                if row is active and row.confirmed:
                    row.cleanup_pending = False
                    continue
                obsolete = tuple(
                    identifier for identifier in row.point_ids if identifier not in keep
                )
                if row.write_operation_id is not None and row.write_operation_id != owner:
                    async with operation_claim(self.sessions, row.write_operation_id) as acquired:
                        if not acquired:
                            continue
                        await self.index.remove_points(row.collection, obsolete)
                        await session.delete(row)
                else:
                    await self.index.remove_points(row.collection, obsolete)
                    await session.delete(row)

    async def recover_cleanup(self) -> None:
        async with self.sessions() as session:
            identifiers = tuple(
                await session.scalars(
                    select(KnowledgeIndexProjection.canonical_revision_id)
                    .where(KnowledgeIndexProjection.cleanup_pending.is_(True))
                    .distinct()
                )
            )
        for identifier in identifiers:
            await self.cleanup_revision(identifier)

    async def publish_metadata(
        self,
        session: AsyncSession,
        scope: SourceScope,
        profile: KnowledgeIndexProfile,
        previous_revision: int,
        revision: int,
        fields: dict[str, MetadataField],
        values: dict[str, MetadataValue],
    ) -> None:
        previous = await session.get(
            KnowledgeIndexProjection,
            (scope.canonical_revision_id, profile.encoding_id, previous_revision),
        )
        if previous is None:
            return
        point = project_metadata(scope, profile, revision, fields, values)
        former = project_metadata(scope, profile, previous_revision, {}, {})
        await self.index.put(
            profile, (models.PointStruct(id=str(point.id), vector={}, payload=point.payload),)
        )
        previous.cleanup_pending = True
        await session.execute(
            insert(KnowledgeIndexProjection)
            .values(
                canonical_revision_id=scope.canonical_revision_id,
                encoding_id=profile.encoding_id,
                metadata_revision=revision,
                collection=profile.collection,
                point_ids=[value for value in previous.point_ids if value != str(former.id)]
                + [str(point.id)],
                artifact_kinds=previous.artifact_kinds,
            )
            .on_conflict_do_nothing()
        )

    def _project(
        self,
        scope: SourceScope,
        canonical: CanonicalManifest,
        representations: RepresentationManifest,
        profile: KnowledgeIndexProfile,
        title: str,
        metadata_revision: int,
        manual_metadata: dict[str, object],
        metadata_fields: dict[str, MetadataField],
    ) -> Generator[ProjectedPoint, None, None]:
        chunks = representations.chunk_content
        if chunks is None:
            raise ValueError("hybrid index artifacts unavailable")
        block_types = {
            item.block.block_id: item.block.type
            for item in self.reader.verify_materialized(canonical)
        }
        extras = (
            read_enrichment_receipt(
                self.store, representations.enrichment, scope.canonical_revision_id
            )
            if representations.enrichment
            else None
        )
        compiled = (
            read_compilation(self.store, representations.compilation)
            if representations.compilation
            else ()
        )
        automatic = extras.document_metadata if extras else {}
        values = metadata_projection_values(metadata_fields, automatic, manual_metadata)
        if canonical.enrichment is not None:
            metadata_fields = canonical.enrichment.metadata_fields | metadata_fields
        metadata = project_metadata(scope, profile, metadata_revision, metadata_fields, values)

        with self.store.open_verified(_reference(chunks)) as stream:
            for line in stream:
                chunk = KnowledgeChunk.model_validate_json(line)
                yield project_chunk(
                    scope,
                    chunk,
                    title,
                    profile,
                    extras.chunks.get(chunk.chunk_id) if extras else None,
                    block_types=tuple(sorted({block_types[item] for item in chunk.block_ids})),
                )
        yield metadata
        for product in compiled:
            if product.template.kind == "wiki":
                continue
            for record in product.records:
                yield project_compilation(scope, profile, product, record)
