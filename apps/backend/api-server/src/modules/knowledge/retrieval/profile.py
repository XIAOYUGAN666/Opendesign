from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RepresentationProfile(BaseModel):
    """Immutable representation settings frozen with each generation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    version: str = Field(min_length=1, max_length=128)
    text_embedding_model: Literal["text-embedding-v4"] = "text-embedding-v4"
    text_dimensions: Literal[2048] = 2048
    visual_embedding_model: Literal["qwen3-vl-embedding"] = "qwen3-vl-embedding"
    visual_dimensions: Literal[2560] = 2560
    sparse_model: Literal["qdrant-bm25-multilingual"] = "qdrant-bm25-multilingual"
    chunking_version: str = Field(min_length=1, max_length=128)


class KnowledgeRetrievalProfileV1(BaseModel):
    """Fixed API-owned limits; never deserialize this from a search request."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    version: Literal["knowledge-retrieval-v1"] = "knowledge-retrieval-v1"
    branch_candidate_limit: int = Field(default=30, ge=2, le=100)
    final_candidate_limit: int = Field(default=8, ge=1, le=30)
    excerpt_max_chars: int = Field(default=1200, ge=1, le=2000)
    visual_count_limit: int = Field(default=3, ge=0, le=8)
    visual_item_bytes: int = Field(default=2_000_000, ge=1, le=8_000_000)
    visual_total_bytes: int = Field(default=6_000_000, ge=1, le=16_000_000)
    mime_types: tuple[Literal["image/png", "image/jpeg", "image/webp"], ...] = (
        "image/png",
        "image/jpeg",
        "image/webp",
    )
    request_timeout_seconds: int = Field(default=45, ge=1, le=120)

    @model_validator(mode="after")
    def validate_relative_limits(self) -> KnowledgeRetrievalProfileV1:
        if self.branch_candidate_limit <= self.final_candidate_limit:
            raise ValueError("branch limit must exceed final limit")
        if self.visual_total_bytes < self.visual_item_bytes:
            raise ValueError("total visual budget must fit one item")
        if not self.mime_types:
            raise ValueError("at least one supported visual MIME is required")
        return self
