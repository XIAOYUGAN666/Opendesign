from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.artifacts.manifest import GenerationManifest
from src.modules.knowledge.artifacts.store import (
    ArtifactIds,
    ArtifactReference,
    ArtifactStore,
    ArtifactStoreError,
)
from src.modules.knowledge.models import (
    CanonicalBlock,
    CanonicalRevision,
    GenerationCanonicalRevision,
    IndexGeneration,
    KnowledgeBase,
    KnowledgeDocument,
    KnowledgeGenerationCatalog,
    SourceRevision,
)


class CatalogConflict(RuntimeError):
    pass


class GenerationNotReady(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class PublishedGeneration:
    generation_id: UUID
    catalog_revision: int


class PublicationService:
    """Internal transaction primitive; no production route is exposed yet."""

    def __init__(
        self, session_factory: async_sessionmaker[AsyncSession], store: ArtifactStore
    ) -> None:
        self.session_factory = session_factory
        self.store = store

    async def publish_generation(
        self, manifest: GenerationManifest, *, expected_catalog_revision: int
    ) -> PublishedGeneration:
        for artifact in manifest.asset_refs:
            ref = ArtifactReference(
                ArtifactIds(artifact.knowledge_base_id, artifact.document_id, artifact.version_id),
                PurePosixPath(artifact.relative_path),
                artifact.size_bytes,
                artifact.sha256,
            )
            try:
                with self.store.open_verified(ref):
                    pass
            except (ArtifactStoreError, OSError, ValueError):
                raise GenerationNotReady("generation asset unavailable") from None
        async with self.session_factory.begin() as session:
            catalog = await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
            if catalog is None or catalog.revision != expected_catalog_revision:
                raise CatalogConflict("catalog changed")
            if manifest.high_water_mark != catalog.high_water_mark:
                raise CatalogConflict("generation is behind the mutation watermark")
            generation = await session.get(
                IndexGeneration, manifest.generation_id, with_for_update=True
            )
            if generation is None or generation.state not in {"ready", "superseded"}:
                raise GenerationNotReady("generation is not ready")
            if (
                generation.manifest_sha256 != manifest.sha256
                or generation.manifest_json != manifest.model_dump(mode="json")
            ):
                raise GenerationNotReady("generation manifest mismatch")
            rows = (
                await session.execute(
                    select(
                        GenerationCanonicalRevision.canonical_revision_id,
                        GenerationCanonicalRevision.source_revision_id,
                    ).where(GenerationCanonicalRevision.generation_id == generation.id)
                )
            ).all()
            if set(rows) != {
                (entry.canonical_revision_id, entry.source_revision_id)
                for entry in manifest.canonical_revisions
            }:
                raise GenerationNotReady("generation canonical mapping mismatch")
            owners = {}
            sources = {}
            for canonical_id, source_id in rows:
                source = await session.get(SourceRevision, source_id)
                canonical = await session.get(CanonicalRevision, canonical_id)
                if source is None or canonical is None:
                    raise GenerationNotReady("generation source unavailable")
                sources[(canonical_id, source_id)] = (source, canonical)
            for base_id in sorted({source.knowledge_base_id for source, _ in sources.values()}):
                base = await session.get(KnowledgeBase, base_id, with_for_update=True)
                if base is None or base.state != "active":
                    raise GenerationNotReady("generation owner unavailable")
            for document_id in sorted({source.document_id for source, _ in sources.values()}):
                document = await session.get(KnowledgeDocument, document_id, with_for_update=True)
                if (
                    document is None
                    or document.state not in {"processing", "active"}
                    or not document.enabled
                ):
                    raise GenerationNotReady("generation document unavailable")
            for (canonical_id, source_id), (source, canonical) in sources.items():
                owners[(source.knowledge_base_id, source.document_id, canonical_id)] = source_id
                artifacts = [
                    item
                    for item in manifest.asset_refs
                    if (item.knowledge_base_id, item.document_id, item.version_id)
                    == (source.knowledge_base_id, source.document_id, canonical_id)
                ]
                if not any(
                    item.relative_path == source.artifact_ref
                    and item.sha256 == source.sha256
                    and item.size_bytes == source.size_bytes
                    for item in artifacts
                ):
                    raise GenerationNotReady("original source integrity is not established")
                if not any(
                    item.relative_path == "manifests/canonical.json"
                    and item.sha256 == canonical.manifest_sha256
                    for item in artifacts
                ):
                    raise GenerationNotReady("canonical manifest integrity is not established")
            for canonical_id, _source_id in rows:
                source, _canonical = sources[(canonical_id, _source_id)]
                blocks = (
                    await session.scalars(
                        select(CanonicalBlock).where(
                            CanonicalBlock.canonical_revision_id == canonical_id
                        )
                    )
                ).all()
                for block in blocks:
                    if not any(
                        item.knowledge_base_id == source.knowledge_base_id
                        and item.document_id == source.document_id
                        and item.version_id == canonical_id
                        and item.relative_path == block.artifact_ref
                        and item.sha256 == block.content_sha256
                        for item in manifest.asset_refs
                    ):
                        raise GenerationNotReady(
                            "canonical block body integrity is not established"
                        )
            for artifact in manifest.asset_refs:
                source_id = owners.get(
                    (artifact.knowledge_base_id, artifact.document_id, artifact.version_id)
                )
                if source_id is None:
                    raise GenerationNotReady("asset escaped canonical ownership")
            if catalog.current_generation_id is not None:
                previous = await session.get(
                    IndexGeneration, catalog.current_generation_id, with_for_update=True
                )
                if previous is None or previous.state != "published":
                    raise GenerationNotReady("current generation invalid")
                previous.state = "superseded"
            generation.state = "published"
            catalog.current_generation_id = generation.id
            catalog.revision += 1
            return PublishedGeneration(generation.id, catalog.revision)
