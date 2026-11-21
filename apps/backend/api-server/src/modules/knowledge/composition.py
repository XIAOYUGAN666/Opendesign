"""Typed application-owned integration bundle for knowledge ingestion."""

from __future__ import annotations

import hashlib
import math
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Protocol
from uuid import UUID

from src.modules.knowledge.integrations.mineru import (
    MinerUArtifactSet,
    MinerUProviderError,
    MinerUStatus,
    MinerUSubmission,
    SourceSegmentInput,
)

if TYPE_CHECKING:
    from src.modules.knowledge.indexing.dense import DenseProvider
    from src.modules.knowledge.ingestion.stages.enrich import EnrichmentProvider
    from src.modules.knowledge.representation.types import (
        IndexCoverage,
        RepresentationManifest,
        RepresentationUnit,
    )
    from src.modules.knowledge.retrieval.profile import RepresentationProfile

RequestGuard = Callable[[], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class EmbeddingInput:
    id: str
    text: str | None = field(default=None, repr=False)
    image: bytes | None = field(default=None, repr=False)
    mime_type: str | None = None


@dataclass(frozen=True, slots=True)
class ProviderObservation:
    model: str
    request_count: int = 0
    retry_count: int = 0
    input_tokens: int | None = None
    image_tokens: int | None = None
    total_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class EmbeddingBatch:
    vectors: dict[str, tuple[float, ...]] = field(repr=False)
    failures: dict[str, str]
    observations: tuple[ProviderObservation, ...] = ()
    input_sha256: dict[str, str] = field(default_factory=dict)
    profile_sha256: str | None = None
    canonical_revision_id: UUID | None = None
    manifest_sha256: str | None = None


@dataclass(frozen=True, slots=True)
class RerankBatch:
    scores: dict[str, float]
    failures: dict[str, str]
    observation: ProviderObservation | None = None


class MinerUPort(Protocol):
    async def submit_file(self, segment: SourceSegmentInput) -> MinerUSubmission: ...

    async def submit_files(
        self, segments: tuple[SourceSegmentInput, ...]
    ) -> tuple[MinerUSubmission, ...]: ...

    async def poll(self, submission: MinerUSubmission) -> MinerUStatus: ...

    async def poll_batch(
        self, submissions: tuple[MinerUSubmission, ...]
    ) -> dict[str, MinerUStatus | MinerUProviderError]: ...

    async def save_all(
        self, submission: MinerUSubmission, destination: Path, *, status: MinerUStatus | None = None
    ) -> MinerUArtifactSet: ...


class EmbeddingPort(Protocol):
    async def embed_text(
        self, items: tuple[EmbeddingInput, ...], *, query: bool, guard: RequestGuard | None = None
    ) -> EmbeddingBatch: ...

    async def embed_visual(
        self, items: tuple[EmbeddingInput, ...], *, query: bool, guard: RequestGuard | None = None
    ) -> EmbeddingBatch: ...


class RerankPort(Protocol):
    async def rerank(
        self,
        query: EmbeddingInput,
        items: tuple[EmbeddingInput, ...],
        *,
        visual: bool,
        guard: RequestGuard | None = None,
    ) -> RerankBatch: ...


class VectorStorePort(Protocol):
    async def ensure_generation(
        self, *, generation_id: UUID, profile: RepresentationProfile
    ) -> None: ...

    async def upsert_representations(
        self, manifest: RepresentationManifest, embeddings: EmbeddingBatch, *, generation_id: UUID
    ) -> IndexCoverage: ...

    async def verify_representations(
        self, manifest: RepresentationManifest, embeddings: EmbeddingBatch, *, generation_id: UUID
    ) -> IndexCoverage: ...

    async def delete_document(
        self, knowledge_base_id: UUID, document_id: UUID, *, generation_ids: tuple[UUID, ...]
    ) -> None: ...

    async def delete_base(
        self, knowledge_base_id: UUID, *, generation_ids: tuple[UUID, ...]
    ) -> None: ...


@dataclass(frozen=True, slots=True)
class KnowledgeIntegrations:
    mineru: MinerUPort
    embeddings: EmbeddingPort
    vector_store: VectorStorePort
    reranker: RerankPort | None = None
    enrichment: EnrichmentProvider | None = None
    dense: DenseProvider | None = None


def representation_vector_space(
    unit: RepresentationUnit, profile: RepresentationProfile
) -> tuple[str, int]:
    return (
        ("visual_dense", profile.visual_dimensions)
        if unit.representation_kind in {"page_visual", "region_visual"}
        else ("text_dense", profile.text_dimensions)
    )


def validate_representation_embeddings(
    manifest: RepresentationManifest, batch: EmbeddingBatch
) -> None:
    expected = {str(u.representation_id): u.input_sha256 for u in manifest.units}
    if (
        batch.manifest_sha256 != manifest.sha256
        or batch.profile_sha256 != manifest.profile.sha256
        or batch.canonical_revision_id != manifest.canonical_revision_id
        or batch.input_sha256 != expected
    ):
        raise ValueError("embedding scope or input digest mismatch")
    if set(batch.vectors) & set(batch.failures) or set(batch.vectors) | set(batch.failures) != set(
        expected
    ):
        raise ValueError("embedding coverage mismatch")
    for unit in manifest.units:
        if unit.representation_kind in {"text", "navigation"}:
            if unit.searchable_text is None:
                raise ValueError("representation text is not hydrated")
            content = unit.searchable_text.encode("utf-8")
            if (len(content), hashlib.sha256(content).hexdigest()) != (
                unit.content_reference.size_bytes,
                unit.content_reference.sha256,
            ):
                raise ValueError("representation manifest text integrity mismatch")
        key = str(unit.representation_id)
        if key in batch.vectors:
            vector = batch.vectors[key]
            if (
                len(vector) != representation_vector_space(unit, manifest.profile)[1]
                or not all(math.isfinite(v) for v in vector)
                or not any(vector)
            ):
                raise ValueError("embedding vector dimensions or values invalid")
    for category in batch.failures.values():
        if not category or len(category) > 80 or not category.replace("_", "").isalnum():
            raise ValueError("invalid safe embedding failure")
