from __future__ import annotations

from uuid import UUID

from src.modules.knowledge.composition import EmbeddingBatch, VectorStorePort
from src.modules.knowledge.representation.types import IndexCoverage, RepresentationManifest


class KnowledgeIndexingStage:
    def __init__(self, store: VectorStorePort) -> None:
        self.store = store

    async def index(
        self, manifest: RepresentationManifest, embeddings: EmbeddingBatch, *, generation_id: UUID
    ) -> IndexCoverage:
        await self.store.ensure_generation(generation_id=generation_id, profile=manifest.profile)
        return await self.store.upsert_representations(
            manifest, embeddings, generation_id=generation_id
        )

    async def verify(
        self, manifest: RepresentationManifest, embeddings: EmbeddingBatch, *, generation_id: UUID
    ) -> IndexCoverage:
        await self.store.ensure_generation(generation_id=generation_id, profile=manifest.profile)
        return await self.store.verify_representations(
            manifest, embeddings, generation_id=generation_id
        )
