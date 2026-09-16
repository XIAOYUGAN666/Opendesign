from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel


class RetrievalWireModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
    )


SnapshotId = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
CorrelationId = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")]


class AllActiveGlobalScope(RetrievalWireModel):
    kind: Literal["all_active_global"]


class SelectedScope(RetrievalWireModel):
    kind: Literal["selected"]
    knowledge_base_ids: tuple[UUID, ...]

    @field_validator("knowledge_base_ids")
    @classmethod
    def canonical_ids(cls, value: tuple[UUID, ...]) -> tuple[UUID, ...]:
        return tuple(sorted(set(value), key=lambda item: item.hex))


KnowledgeSearchScope = Annotated[
    AllActiveGlobalScope | SelectedScope,
    Field(discriminator="kind"),
]


class SafeSearchCorrelation(RetrievalWireModel):
    thread_id: CorrelationId | None = None
    run_id: CorrelationId | None = None
    task_tool_call_id: CorrelationId | None = None


class KnowledgeSearchRequest(RetrievalWireModel):
    query: str = Field(min_length=1, max_length=1024, repr=False)
    scope: KnowledgeSearchScope
    expected_snapshot_id: SnapshotId | None = None
    correlation: SafeSearchCorrelation | None = None

    @field_validator("query")
    @classmethod
    def query_bytes_are_bounded(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 4096:
            raise ValueError("query exceeds byte limit")
        return value


RetrievalBranch = Literal["text_dense", "text_sparse", "multimodal_dense"]


class SafeEvidence(RetrievalWireModel):
    evidence_key: str = Field(min_length=1, max_length=128)
    knowledge_base_id: UUID
    knowledge_base_name: str = Field(min_length=1, max_length=120)
    document_id: UUID
    document_name: str = Field(min_length=1, max_length=255)
    version_id: UUID
    point_id: UUID
    point_kind: str = Field(min_length=1, max_length=40)
    page_index: int | None = Field(default=None, ge=0)
    page_range: tuple[int, int] | None = None
    excerpt: str = Field(max_length=2000, repr=False)
    mime_type: Literal["image/png", "image/jpeg", "image/webp"] | None = None
    has_visual: bool = False
    retrieval_branches: tuple[RetrievalBranch, ...] = ()


class VisualPart(RetrievalWireModel):
    evidence_key: str = Field(min_length=1, max_length=128)
    mime_type: Literal["image/png", "image/jpeg", "image/webp"]
    data_base64: str = Field(min_length=1, repr=False)


class RetrievalDiagnostics(RetrievalWireModel):
    candidate_count: int = Field(ge=0)
    returned_count: int = Field(ge=0)
    snapshot_attempt_count: int = Field(ge=0, le=2)


class KnowledgeSearchResponse(RetrievalWireModel):
    status: Literal["success", "no_evidence", "partial"]
    snapshot_id: SnapshotId
    resolved_knowledge_base_ids: tuple[UUID, ...]
    evidence: tuple[SafeEvidence, ...]
    visual_parts: tuple[VisualPart, ...]
    limitations: tuple[str, ...]
    diagnostics: RetrievalDiagnostics
