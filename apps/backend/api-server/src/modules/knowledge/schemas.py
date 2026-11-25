from __future__ import annotations

from datetime import datetime
from pathlib import PurePosixPath
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    JsonValue,
    SecretStr,
    model_validator,
)
from pydantic.alias_generators import to_camel

from src.modules.knowledge.enums import (
    DeletionState,
    DocumentState,
    IngestionStage,
    KnowledgeBaseState,
    KnowledgeErrorCategory,
    SourceKind,
)
from src.modules.knowledge.ingestion.chunking.registry import ChunkingPlan, ChunkTemplateName
from src.modules.knowledge.ingestion.compilation.library_products import (
    LibraryArtifactContent,
    LibraryKind,
)
from src.modules.knowledge.ingestion.stages.enrich import MetadataValue
from src.modules.knowledge.representation.formats import (
    NativeLocationKind,
    ParserRoute,
    VisualCapability,
)
from src.modules.knowledge.retrieval.contracts import SourceLocation


class KnowledgeSchema(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid", str_strip_whitespace=True
    )


class KnowledgeBaseCreate(KnowledgeSchema):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    chunk_template: ChunkTemplateName = Field(
        default="general", exclude_if=lambda value: value == "general"
    )


class KnowledgeBasePatch(KnowledgeSchema):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    sort_order: int | None = Field(default=None, ge=0)
    chunk_template: ChunkTemplateName | None = None

    @model_validator(mode="after")
    def require_change(self) -> KnowledgeBasePatch:
        if not self.model_fields_set:
            raise ValueError("knowledge base patch requires a change")
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("knowledge base name cannot be null")
        if "sort_order" in self.model_fields_set and self.sort_order is None:
            raise ValueError("knowledge base sort order cannot be null")
        if "chunk_template" in self.model_fields_set and self.chunk_template is None:
            raise ValueError("knowledge base chunk template cannot be null")
        return self


class UrlIngestionRequest(KnowledgeSchema):
    url: SecretStr = Field(min_length=1, max_length=2048, repr=False)


class EmptyKnowledgeCommand(KnowledgeSchema):
    pass


class DocumentMetadataPatch(KnowledgeSchema):
    values: dict[str, MetadataValue | None] = Field(min_length=1, max_length=100)
    expected_revision: int | None = Field(default=None, ge=0)


class DocumentMetadataBatchItem(DocumentMetadataPatch):
    document_id: UUID


class DocumentMetadataBatch(KnowledgeSchema):
    documents: tuple[DocumentMetadataBatchItem, ...] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def unique_documents(self) -> DocumentMetadataBatch:
        if len({item.document_id for item in self.documents}) != len(self.documents):
            raise ValueError("duplicate document")
        return self


class DocumentMetadataView(KnowledgeSchema):
    document_id: UUID
    canonical_revision_id: UUID | None
    revision: int
    values: dict[str, MetadataValue]
    manual_fields: tuple[str, ...]


class DocumentReprocessingCommand(KnowledgeSchema):
    document_ids: tuple[UUID, ...] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def unique(self) -> DocumentReprocessingCommand:
        if len(set(self.document_ids)) != len(self.document_ids):
            raise ValueError("duplicate document")
        return self


class LibraryArtifactSummary(KnowledgeSchema):
    version_id: UUID
    key: str
    kind: LibraryKind
    title: str
    slug: str | None
    active: bool
    origin: Literal["manual", "automatic"]
    note: str | None
    previous_version_id: UUID | None
    published_at: datetime


class LibraryArtifactPage(KnowledgeSchema):
    items: tuple[LibraryArtifactSummary, ...]
    pending: int
    next_offset: int | None


class LibraryArtifactDetail(KnowledgeSchema):
    version: LibraryArtifactSummary
    content: LibraryArtifactContent
    markdown: str


class LibraryArtifactDiff(KnowledgeSchema):
    before: UUID
    after: UUID
    lines: tuple[str, ...]


class WikiPublishCommand(KnowledgeSchema):
    markdown: str = Field(min_length=1, max_length=1_000_000, repr=False)
    note: str = Field(min_length=1, max_length=1000)


class KnowledgeBaseView(KnowledgeSchema):
    id: UUID
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    chunk_template: ChunkTemplateName = Field(
        default="general", exclude_if=lambda value: value == "general"
    )
    sort_order: int = Field(ge=0)
    state: KnowledgeBaseState
    document_count: int = Field(ge=0)
    processing_count: int = Field(ge=0)
    failed_count: int = Field(ge=0)
    created_at: datetime
    updated_at: datetime


class KnowledgeDocumentVersionView(KnowledgeSchema):
    id: UUID
    version_number: int = Field(gt=0)
    source_revision_id: UUID
    source_sha256: str = Field(pattern="^[0-9a-f]{64}$")
    canonical_manifest_sha256: str = Field(pattern="^[0-9a-f]{64}$")
    parser_version: str
    normalizer_version: str
    source_mime_type: str
    source_size_bytes: int = Field(ge=0)
    segmented: bool | None
    segment_count: int | None = Field(ge=0)
    block_count: int = Field(ge=0)
    chunk_count: int = Field(ge=0)
    point_count: int | None = Field(ge=0)
    publish_state: Literal["pending", "published", "superseded", "failed"]
    created_at: datetime
    published_at: datetime | None


class KnowledgeDocumentView(KnowledgeSchema):
    effective_template: ChunkTemplateName | None = None
    published_template: ChunkTemplateName | None = None
    id: UUID
    knowledge_base_id: UUID
    source_kind: SourceKind
    display_name: str = Field(min_length=1, max_length=255)
    display_url: str | None = Field(default=None, max_length=2048)
    current_version_id: UUID | None
    state: DocumentState
    enabled: bool
    revision: int = Field(gt=0)
    index_coverage: Literal["complete", "partial", "unverified"] | None
    chunk_count: int | None = Field(default=None, ge=0)
    source_mime_type: str | None = None
    source_size_bytes: int | None = Field(default=None, ge=0)
    latest_ingestion: KnowledgeIngestionView | None = None
    created_at: datetime
    updated_at: datetime


class KnowledgeDocumentDetailView(KnowledgeDocumentView):
    versions: tuple[KnowledgeDocumentVersionView, ...]


class KnowledgeBaseDetailView(KnowledgeBaseView):
    documents: tuple[KnowledgeDocumentView, ...]


KnowledgeVersionView = KnowledgeDocumentVersionView


class KnowledgeIngestionView(KnowledgeSchema):
    id: UUID
    knowledge_base_id: UUID
    document_id: UUID | None
    source_kind: SourceKind
    display_name: str
    stage: IngestionStage
    progress: int = Field(ge=0, le=100)
    attempt: int = Field(ge=1)
    segment_count: int | None = Field(default=None, ge=0)
    error_category: KnowledgeErrorCategory | None
    created_at: datetime
    updated_at: datetime


class KnowledgeFormatCapabilityView(KnowledgeSchema):
    extension: str = Field(pattern=r"^\.[a-z0-9]{1,15}$")
    mime_type: str = Field(min_length=3, max_length=127)
    parser_route: ParserRoute
    native_location_kind: NativeLocationKind
    visual_capability: VisualCapability


class KnowledgeIngestionPolicyView(KnowledgeSchema):
    formats: tuple[KnowledgeFormatCapabilityView, ...] = Field(min_length=1, max_length=64)
    max_files_per_selection: Literal[20]
    max_local_source_bytes: int = Field(gt=0)
    provider_submission_bytes: int = Field(gt=0)
    provider_submission_pages: int = Field(gt=0)
    pdf_auto_segmentation: Literal[True]


class DeletionView(KnowledgeSchema):
    id: UUID
    knowledge_base_id: UUID
    document_id: UUID | None
    state: DeletionState
    error_category: KnowledgeErrorCategory | None
    created_at: datetime
    updated_at: datetime


class DocumentDeletionView(KnowledgeSchema):
    document_id: UUID
    display_name: str
    state: DeletionState


class DeletionJournalSnapshot(KnowledgeSchema):
    target_version_ids: tuple[UUID, ...]
    artifact_roots: tuple[str, ...]

    @model_validator(mode="after")
    def require_safe_relative_artifact_roots(self) -> DeletionJournalSnapshot:
        for value in self.artifact_roots:
            path = PurePosixPath(value)
            if (
                not value
                or "\\" in value
                or path.is_absolute()
                or ":" in value
                or any(part in {"", ".", ".."} for part in path.parts)
            ):
                raise ValueError("artifact roots must be normalized relative POSIX paths")
        return self


class LocalFileSelection(KnowledgeSchema):
    ordinal: int = Field(ge=0, lt=20)
    selected_path: str = Field(min_length=1, max_length=32767, repr=False)


class LocalFileIngestionRequest(KnowledgeSchema):
    idempotency_key: UUID
    files: tuple[LocalFileSelection, ...] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def require_unique_ordered_ordinals(self) -> LocalFileIngestionRequest:
        ordinals = [item.ordinal for item in self.files]
        if len(ordinals) != len(set(ordinals)):
            raise ValueError("local file ordinals must be unique")
        if ordinals != sorted(ordinals):
            raise ValueError("local files must be supplied in ordinal order")
        return self


class VersionedLocalFileIngestionRequest(LocalFileIngestionRequest):
    replace_document_id: UUID | None = None

    @model_validator(mode="after")
    def require_one_replacement_file(self) -> VersionedLocalFileIngestionRequest:
        if self.replace_document_id is not None and len(self.files) != 1:
            raise ValueError("a document replacement requires exactly one file")
        return self


class DocumentChunkingCommand(KnowledgeSchema):
    template: ChunkTemplateName | None


class DocumentChunkingView(KnowledgeSchema):
    template: ChunkTemplateName | None
    compatible: tuple[ChunkTemplateName, ...]
    effective: ChunkingPlan
    published: ChunkingPlan | None = None


KnowledgePointKind = Literal[
    "text_chunk", "image", "chart", "table", "formula", "code", "auxiliary"
]


class KnowledgeSourceLink(KnowledgeSchema):
    page_index: int | None = Field(default=None, ge=0)
    bbox: tuple[float, float, float, float] | None = None
    coordinate_space: Literal["normalized_1000", "normalized_1", "page_points"] | None = None

    @model_validator(mode="after")
    def coordinates_require_space(self) -> KnowledgeSourceLink:
        if self.bbox is not None:
            if self.page_index is None or self.coordinate_space is None:
                raise ValueError("coordinates require a page and coordinate space")
            x1, y1, x2, y2 = self.bbox
            if not (0 <= x1 <= x2 and 0 <= y1 <= y2):
                raise ValueError("invalid bounding rectangle")
            limit = {"normalized_1000": 1000, "normalized_1": 1}.get(self.coordinate_space)
            if limit is not None and (x2 > limit or y2 > limit):
                raise ValueError("coordinates exceed declared space")
        return self


class KnowledgeContentSchema(KnowledgeSchema):
    model_config = ConfigDict(str_strip_whitespace=False)


class KnowledgeTextContent(KnowledgeContentSchema):
    kind: Literal["text_chunk"] = "text_chunk"
    text: str
    structure: tuple[JsonValue, ...] = ()


class KnowledgeImageContent(KnowledgeContentSchema):
    kind: Literal["image"] = "image"
    asset_ids: tuple[UUID, ...]
    caption: str | None = None
    footnotes: str | None = None
    recognized_text: str | None = None


class KnowledgeChartContent(KnowledgeContentSchema):
    kind: Literal["chart"] = "chart"
    asset_ids: tuple[UUID, ...] = ()
    html: str | None = None
    caption: str | None = None
    footnotes: str | None = None


class KnowledgeTableContent(KnowledgeContentSchema):
    kind: Literal["table"] = "table"
    html: str | None = None
    asset_ids: tuple[UUID, ...] = ()
    caption: str | None = None
    footnotes: str | None = None


class KnowledgeFormulaContent(KnowledgeContentSchema):
    kind: Literal["formula"] = "formula"
    latex: str | None = None
    math_type: str | None = None
    asset_ids: tuple[UUID, ...] = ()


class KnowledgeCodeContent(KnowledgeContentSchema):
    model_config = ConfigDict(str_strip_whitespace=False)
    kind: Literal["code"] = "code"
    text: str
    language: str | None = None
    caption: str | None = None


class KnowledgeAuxiliaryContent(KnowledgeContentSchema):
    kind: Literal["auxiliary"] = "auxiliary"
    text: str
    role: Literal["page_header", "page_footer", "page_number", "page_footnote", "page_aside_text"]


KnowledgeChunkContent = Annotated[
    KnowledgeTextContent
    | KnowledgeImageContent
    | KnowledgeChartContent
    | KnowledgeTableContent
    | KnowledgeFormulaContent
    | KnowledgeCodeContent
    | KnowledgeAuxiliaryContent,
    Field(discriminator="kind"),
]


def _parse_http_page_size(value: object) -> object:
    return int(value) if isinstance(value, str) and value.isdecimal() else value


KnowledgeChunkPageSize = Annotated[
    Literal[20, 50, 100, 150],
    BeforeValidator(_parse_http_page_size),
]


class KnowledgeChunkQuery(KnowledgeSchema):
    version_id: UUID | None = None
    page: int = Field(default=1, ge=1)
    page_size: KnowledgeChunkPageSize = 20
    search: str = Field(default="", max_length=255)
    point_kinds: tuple[KnowledgePointKind, ...] = ()
    enabled: tuple[bool, ...] = ()


class KnowledgeChunkView(KnowledgeSchema):
    chunk_id: UUID
    version_id: UUID
    revision: int = Field(gt=0)
    point_kind: KnowledgePointKind
    enabled: bool
    content: KnowledgeChunkContent | None = None
    content_asset_id: UUID | None = None
    location: SourceLocation
    source_links: tuple[KnowledgeSourceLink, ...] = ()
    editable_fields: tuple[str, ...] = ()
    origin: Literal["parsed", "edited", "manual"]

    @model_validator(mode="after")
    def exactly_one_content(self) -> KnowledgeChunkView:
        if (self.content is None) == (self.content_asset_id is None):
            raise ValueError("exactly one content representation is required")
        if self.content is not None and self.content.kind != self.point_kind:
            raise ValueError("content kind does not match point kind")
        return self


class KnowledgeFacet(KnowledgeSchema):
    value: str
    count: int = Field(ge=0)


class KnowledgeChunkPage(KnowledgeSchema):
    knowledge_base_id: UUID
    document_id: UUID
    version_id: UUID
    items: tuple[KnowledgeChunkView, ...]
    total: int = Field(ge=0)
    filtered_total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: KnowledgeChunkPageSize
    facets: dict[str, tuple[KnowledgeFacet, ...]]


class KnowledgeSourcePage(KnowledgeSchema):
    version_id: UUID
    page: int = Field(ge=1)
    pages: int = Field(ge=1)
    page_size: KnowledgeChunkPageSize
    located_chunk_id: UUID | None = None
    items: tuple[KnowledgeChunkView, ...]


class KnowledgeChunkPatch(KnowledgeSchema):
    model_config = ConfigDict(str_strip_whitespace=False)
    chunk_id: UUID
    expected_revision: int = Field(gt=0)
    fields: dict[str, str | None] = Field(default_factory=dict)

    @model_validator(mode="after")
    def safe_editable_fields(self) -> KnowledgeChunkPatch:
        allowed = {"text", "caption", "footnotes", "recognized_text", "html", "latex", "language"}
        if not self.fields or not set(self.fields) <= allowed:
            raise ValueError("patch requires editable content fields")
        return self


class KnowledgeChunkCreate(KnowledgeSchema):
    chunk_id: UUID
    content: KnowledgeChunkContent
    enabled: bool = True
    source_links: tuple[KnowledgeSourceLink, ...] = ()

    @model_validator(mode="after")
    def manual_image_requires_asset(self) -> KnowledgeChunkCreate:
        if self.content.kind == "image" and not self.content.asset_ids:
            raise ValueError("manual image requires an owned asset")
        return self


class KnowledgeChunkTarget(KnowledgeSchema):
    chunk_id: UUID
    expected_revision: int = Field(gt=0)


class KnowledgeChunkMutationCommand(KnowledgeSchema):
    action: Literal["create", "patch", "enable", "disable", "delete"]
    targets: tuple[KnowledgeChunkTarget, ...] = ()
    create: KnowledgeChunkCreate | None = None
    patch: KnowledgeChunkPatch | None = None

    @model_validator(mode="after")
    def exact_action_payload(self) -> KnowledgeChunkMutationCommand:
        if self.action == "create":
            valid = self.create is not None and self.patch is None and not self.targets
        elif self.action == "patch":
            valid = self.patch is not None and self.create is None and not self.targets
        else:
            valid = bool(self.targets) and self.create is None and self.patch is None
        if not valid or len({item.chunk_id for item in self.targets}) != len(self.targets):
            raise ValueError("action payload is invalid")
        return self


class KnowledgeOperationItem(KnowledgeSchema):
    target_id: UUID
    state: Literal["applied", "skipped", "conflict", "failed"]
    reason: str | None = None


class KnowledgeOperationView(KnowledgeSchema):
    operation_id: UUID
    state: Literal["queued", "running", "applied", "partial", "failed", "conflict"]
    items: tuple[KnowledgeOperationItem, ...] = ()
    published_version_id: UUID | None = None
    error_category: KnowledgeErrorCategory | None = None


class KnowledgeAssetView(KnowledgeSchema):
    asset_id: UUID
    media_type: str
    size_bytes: int = Field(ge=0)
    sha256: str = Field(pattern="^[0-9a-f]{64}$")


class KnowledgePreviewView(KnowledgeSchema):
    status: Literal["ready", "unavailable"]
    kind: Literal["pdf", "image", "html", "none"]
    asset_id: UUID | None = None
    page_count: int | None = Field(default=None, gt=0)
    reason: str | None = None


class KnowledgeDocumentPatch(KnowledgeSchema):
    expected_revision: int = Field(gt=0)
    display_name: str | None = Field(default=None, min_length=1, max_length=255)
    enabled: bool | None = None

    @model_validator(mode="after")
    def requires_change(self) -> KnowledgeDocumentPatch:
        if self.display_name is None and self.enabled is None:
            raise ValueError("document patch requires a change")
        return self


class KnowledgeBaseOrderView(KnowledgeSchema):
    base_ids: tuple[UUID, ...]
    order_revision: str = Field(pattern="^[0-9a-f]{64}$")


class KnowledgeBaseOrderCommand(KnowledgeSchema):
    base_ids: tuple[UUID, ...]
    expected_order_revision: str = Field(pattern="^[0-9a-f]{64}$")


PROCESSING_LOG_LIMIT = 1000


class KnowledgeProcessingLog(KnowledgeSchema):
    time: datetime
    stage: IngestionStage
    attempt: int = Field(ge=1)
    error_category: KnowledgeErrorCategory | None = None


class KnowledgeDocumentInfo(KnowledgeSchema):
    document: KnowledgeDocumentDetailView
    started_at: datetime | None = None
    finished_at: datetime | None = None
    logs: tuple[KnowledgeProcessingLog, ...] = Field(default=(), max_length=PROCESSING_LOG_LIMIT)


class KnowledgeDocumentTarget(KnowledgeSchema):
    document_id: UUID
    expected_revision: int = Field(gt=0)


class KnowledgeDocumentBatchCommand(KnowledgeSchema):
    action: Literal["enable", "disable", "download", "delete"]
    targets: tuple[KnowledgeDocumentTarget, ...] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def unique_targets(self) -> KnowledgeDocumentBatchCommand:
        if len({item.document_id for item in self.targets}) != len(self.targets):
            raise ValueError("document targets must be unique")
        return self


class KnowledgeDownloadView(KnowledgeAssetView):
    version_id: UUID
    filename: str


class KnowledgeImageIntakeRequest(KnowledgeSchema):
    idempotency_key: UUID
    selected_path: str = Field(min_length=1, max_length=32767, repr=False)


class KnowledgeImageIntakeView(KnowledgeAssetView):
    intake_id: UUID


KnowledgeDocumentView.model_rebuild()
KnowledgeDocumentDetailView.model_rebuild()
KnowledgeBaseDetailView.model_rebuild()
