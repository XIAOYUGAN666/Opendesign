from __future__ import annotations

import hashlib
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.modules.knowledge.retrieval.profile import canonical_json_bytes

TEXT_EMBEDDING_MODEL = "qwen3.7-text-embedding-flash"
TEXT_EMBEDDING_DIMENSIONS = 1024


class DenseEncoding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: Literal["dashscope"] = "dashscope"
    model: str = Field(default=TEXT_EMBEDDING_MODEL, min_length=1, max_length=100)
    revision: str = Field(default="provider-default", min_length=1, max_length=100)
    dimensions: int = Field(default=TEXT_EMBEDDING_DIMENSIONS, ge=1, le=4096)
    document_task: Literal["document"] = "document"
    query_task: Literal["query"] = "query"
    preprocessing: Literal["utf8-v1"] = "utf8-v1"
    # An operator can assign the same space only to provider-backed aliases
    # proven to have identical coordinate semantics for this encoding.
    compatibility_space: str | None = Field(default=None, min_length=1, max_length=100)

    @property
    def space(self) -> tuple[object, ...]:
        identity = (
            ("compatible", self.compatibility_space)
            if self.compatibility_space
            else ("model", self.model, self.revision)
        )
        return (
            self.provider,
            identity,
            self.dimensions,
            self.document_task,
            self.query_task,
            self.preprocessing,
        )


class KnowledgeIndexProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    vector_input: Literal["body", "questions", "summary"] = "body"
    # Older library rows stored an empty profile and relied on these defaults.
    # New libraries persist their encoding explicitly.
    encoding: DenseEncoding = Field(
        default_factory=lambda: DenseEncoding(model="text-embedding-v4", dimensions=2048)
    )
    qdrant_schema: Literal["hybrid-rag-v1"] = "hybrid-rag-v1"

    def can_switch_without_rebuild(self, candidate: KnowledgeIndexProfile) -> bool:
        return (
            self.vector_input == candidate.vector_input
            and self.encoding.space == candidate.encoding.space
        )

    @property
    def collection(self) -> str:
        return f"knowledge_hybrid_rag_v1_{self.encoding.dimensions}_cosine"

    @property
    def dense_space_id(self) -> str:
        return hashlib.sha256(canonical_json_bytes(self.encoding.space)).hexdigest()

    @property
    def encoding_id(self) -> str:
        body = (self.qdrant_schema, self.vector_input, self.dense_space_id)
        return hashlib.sha256(canonical_json_bytes(body)).hexdigest()
