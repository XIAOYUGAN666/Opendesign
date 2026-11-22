from __future__ import annotations

from datetime import datetime
from math import isfinite
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel

from src.modules.knowledge.indexing.profile import KnowledgeIndexProfile
from src.modules.knowledge.ingestion.compilation import CompilationKind
from src.modules.knowledge.retrieval.profile import RepresentationProfile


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


class PublishedRevisionView(RetrievalWireModel):
    knowledge_base_id: UUID
    document_id: UUID
    source_revision_id: UUID
    canonical_revision_id: UUID
    metadata_revision: int | None = None
    artifact_kinds: tuple[CompilationKind, ...] = ()


class PublishedIndexView(RetrievalWireModel):
    collection: str
    generation_id: UUID
    profile_sha256: str
    profile: RepresentationProfile


class PublishedLibraryIndexView(RetrievalWireModel):
    knowledge_base_id: UUID
    collection: str
    encoding_id: str
    dense_space_id: str
    profile: KnowledgeIndexProfile


class PublishedLibraryArtifactView(RetrievalWireModel):
    knowledge_base_id: UUID
    version_id: UUID
    kind: Literal["navigation", "graph", "mindmap", "timeline", "wiki"]
    collection: str
    encoding_id: str


class PublicationSnapshotView(ResearchContextView):
    catalog_revision: int = Field(ge=0)
    knowledge_base_ids: tuple[UUID, ...]
    members: tuple[PublishedRevisionView, ...]
    index: PublishedIndexView | None
    libraries: tuple[PublishedLibraryIndexView, ...] = ()
    artifacts: tuple[PublishedLibraryArtifactView, ...] = ()


class ResearchValidateRequest(RetrievalWireModel):
    correlation: SafeSearchCorrelation
    evidence: tuple[EvidenceLocator, ...] = Field(max_length=256)


class PublishedDocumentsRequest(RetrievalWireModel):
    correlation: SafeSearchCorrelation
    knowledge_base_id: UUID | None = None
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=30, ge=1, le=100)


class PublishedDocumentEntry(PublishedRevisionView):
    name: str


class PublishedDocumentsPage(RetrievalWireModel):
    items: tuple[PublishedDocumentEntry, ...]
    next_offset: int | None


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
