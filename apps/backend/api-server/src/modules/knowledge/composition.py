"""Typed application-owned integration bundle for knowledge ingestion."""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Literal, Protocol, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.modules.knowledge.ingestion.sources.url import PublicWebPageSource
from src.modules.knowledge.integrations.mineru import (
    MinerUArtifactSet,
    MinerUStatus,
    MinerUSubmission,
    SourceSegmentInput,
)

if TYPE_CHECKING:
    from src.modules.knowledge.integrations.qdrant import KnowledgePoint, PointVerification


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
    vectors: dict[str, tuple[float, ...]]
    failures: dict[str, str]
    observation: ProviderObservation | None = None


@dataclass(frozen=True, slots=True)
class RerankBatch:
    scores: dict[str, float]
    failures: dict[str, str]
    observation: ProviderObservation | None = None


class EmbeddingUsage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    prompt_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)
    cost: float | None = Field(default=None, ge=0)


class TextEmbeddingInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    attribution_id: UUID | None = None
    content: str = Field(min_length=1, repr=False)
    input_sha256: str = Field(min_length=64, max_length=64)

    @classmethod
    def from_content(cls, content: str, *, attribution_id: UUID | None = None) -> Self:
        return cls(
            attribution_id=attribution_id,
            content=content,
            input_sha256=hashlib.sha256(content.encode()).hexdigest(),
        )


class MultimodalEmbeddingInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    attribution_id: UUID
    point_kind: Literal["image", "chart", "table", "formula"]
    asset_bytes: bytes = Field(min_length=1, repr=False)
    media_type: Literal["image/png", "image/jpeg", "image/webp"]
    text: str | None = Field(default=None, repr=False)
    input_sha256: str = Field(min_length=64, max_length=64)

    @classmethod
    def from_asset(
        cls,
        attribution_id: UUID,
        point_kind: Literal["image", "chart", "table", "formula"],
        asset_bytes: bytes,
        media_type: Literal["image/png", "image/jpeg", "image/webp"],
        *,
        text: str | None = None,
    ) -> Self:
        digest = hashlib.sha256()
        digest.update(point_kind.encode())
        digest.update(b"\0")
        digest.update((text or "").encode())
        digest.update(b"\0")
        digest.update(media_type.encode())
        digest.update(b"\0")
        digest.update(asset_bytes)
        return cls(
            attribution_id=attribution_id,
            point_kind=point_kind,
            asset_bytes=asset_bytes,
            media_type=media_type,
            text=text,
            input_sha256=digest.hexdigest(),
        )


class DenseEmbedding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    attribution_id: UUID | None = None
    model: str = Field(min_length=1)
    dimensions: int = Field(gt=0)
    input_sha256: str = Field(min_length=64, max_length=64)
    values: tuple[float, ...] = Field(repr=False)
    provider_request_id: str | None = None
    usage: EmbeddingUsage | None = None

    @model_validator(mode="after")
    def vector_matches_dimensions(self) -> Self:
        if len(self.values) != self.dimensions or not all(
            math.isfinite(value) for value in self.values
        ):
            raise ValueError("dense vector dimensions do not match")
        return self


class SparseEmbedding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    attribution_id: UUID | None = None
    model: str = Field(min_length=1)
    tokenizer_version: str = Field(min_length=1)
    input_sha256: str = Field(min_length=64, max_length=64)
    indices: tuple[int, ...] = Field(repr=False)
    values: tuple[float, ...] = Field(repr=False)

    @model_validator(mode="after")
    def sparse_arrays_align(self) -> Self:
        if (
            not self.indices
            or len(self.indices) != len(self.values)
            or tuple(sorted(self.indices)) != self.indices
            or len(set(self.indices)) != len(self.indices)
            or any(index < 0 for index in self.indices)
            or not all(math.isfinite(value) for value in self.values)
        ):
            raise ValueError("sparse vector arrays do not align")
        return self


class MinerUPort(Protocol):
    async def submit_file(self, segment: SourceSegmentInput) -> MinerUSubmission: ...

    async def submit_webpage(self, source: PublicWebPageSource) -> MinerUSubmission: ...

    async def poll(self, submission: MinerUSubmission) -> MinerUStatus: ...

    async def save_all(
        self, submission: MinerUSubmission, destination: Path
    ) -> MinerUArtifactSet: ...


class TextEmbeddingPort(Protocol):
    async def embed_documents(
        self, inputs: tuple[TextEmbeddingInput, ...]
    ) -> tuple[DenseEmbedding, ...]: ...

    async def embed_query(self, query: str) -> DenseEmbedding: ...


class SparseEmbeddingPort(Protocol):
    async def embed_documents(self, inputs: tuple[str, ...]) -> tuple[SparseEmbedding, ...]: ...

    async def embed_query(self, query: str) -> SparseEmbedding: ...


class MultimodalEmbeddingPort(Protocol):
    async def embed_assets(
        self, inputs: tuple[MultimodalEmbeddingInput, ...]
    ) -> tuple[DenseEmbedding, ...]: ...

    async def embed_text_query(self, query: str) -> DenseEmbedding: ...


class VectorStorePort(Protocol):
    async def ensure_schema(self) -> None: ...

    async def upsert_points(
        self, knowledge_base_id: UUID, points: tuple[KnowledgePoint, ...]
    ) -> None: ...

    async def verify_points(
        self, knowledge_base_id: UUID, point_ids: tuple[UUID, ...]
    ) -> PointVerification: ...

    async def delete_document(self, knowledge_base_id: UUID, document_id: UUID) -> None: ...

    async def delete_base(self, knowledge_base_id: UUID) -> None: ...

    async def delete_version(
        self, knowledge_base_id: UUID, document_id: UUID, version_id: UUID
    ) -> None: ...

    async def count_version(
        self, knowledge_base_id: UUID, document_id: UUID, version_id: UUID
    ) -> int: ...


@dataclass(frozen=True, slots=True)
class KnowledgeIntegrations:
    mineru: MinerUPort
    text_embeddings: TextEmbeddingPort
    sparse_embeddings: SparseEmbeddingPort
    multimodal_embeddings: MultimodalEmbeddingPort
    vector_store: VectorStorePort
