from __future__ import annotations

from datetime import datetime
from math import isfinite
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel


class RetrievalWireModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
    )


class PageLocation(RetrievalWireModel):
    kind: Literal["page"]
    physical_page: int = Field(ge=1)
    printed_label: str | None = None
    region: PageRegion | None = None


class PageRegion(RetrievalWireModel):
    bbox: tuple[float, float, float, float]
    coordinate_space: Literal["normalized_1000", "normalized_1", "page_points"]
    rotation_degrees: Literal[0, 90, 180, 270] = 0

    @model_validator(mode="after")
    def valid_region(self) -> PageRegion:
        left, top, right, bottom = self.bbox
        if not all(isfinite(value) for value in self.bbox) or left >= right or top >= bottom:
            raise ValueError("invalid region")
        if self.coordinate_space != "page_points":
            maximum = 1 if self.coordinate_space == "normalized_1" else 1000
            if min(self.bbox) < 0 or max(self.bbox) > maximum:
                raise ValueError("region outside coordinate space")
        return self


class SlideLocation(RetrievalWireModel):
    kind: Literal["slide"]
    slide_number: int = Field(ge=1)
    object_id: str | None = None


class SheetLocation(RetrievalWireModel):
    kind: Literal["sheet"]
    sheet_name: str = Field(min_length=1, max_length=255)
    cell_range: str | None = None


class DocumentLocation(RetrievalWireModel):
    kind: Literal["document"]
    paragraph: int = Field(ge=1)


class UnknownLocation(RetrievalWireModel):
    kind: Literal["unknown"]


class WebLocation(RetrievalWireModel):
    kind: Literal["web"]
    fragment: str | None = Field(default=None, max_length=255)


class ImageLocation(RetrievalWireModel):
    kind: Literal["image"]
    region: PageRegion | None = None


SourceLocation = Annotated[
    PageLocation
    | SlideLocation
    | SheetLocation
    | DocumentLocation
    | WebLocation
    | ImageLocation
    | UnknownLocation,
    Field(discriminator="kind"),
]


class EvidenceLocator(RetrievalWireModel):
    canonical_revision_id: UUID
    block_id: UUID
    location: SourceLocation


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


class ResearchOpenRequest(RetrievalWireModel):
    scope: KnowledgeSearchScope
    correlation: SafeSearchCorrelation


class ResearchContextView(RetrievalWireModel):
    id: UUID
    expires_at: datetime


class ResearchValidateRequest(RetrievalWireModel):
    correlation: SafeSearchCorrelation
    evidence: tuple[EvidenceLocator, ...] = Field(max_length=256)


class EvidenceValidity(RetrievalWireModel):
    status: Literal["valid", "unavailable"]
    context_id: UUID | None = None
    expires_at: datetime | None = None

    @model_validator(mode="after")
    def validate_handle(self) -> EvidenceValidity:
        if self.status == "valid":
            if self.context_id is None or self.expires_at is None:
                raise ValueError("valid evidence requires a current research handle")
        elif self.context_id is not None or self.expires_at is not None:
            raise ValueError("unavailable evidence cannot grant a research handle")
        return self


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
