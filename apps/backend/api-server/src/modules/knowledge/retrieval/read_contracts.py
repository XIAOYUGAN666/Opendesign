"""Authoritative API contracts for scoped original evidence and enumeration."""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, JsonValue, StringConstraints, model_validator

from src.modules.attachments.schemas import AttachmentScope
from src.modules.knowledge.ingestion.compilation import CompilationKind
from src.modules.knowledge.ingestion.compilation.contracts import CompilationRecord
from src.modules.knowledge.ingestion.stages.normalize import TextFormat
from src.modules.knowledge.retrieval.contracts import (
    EvidenceLocator,
    PageLocation,
    RetrievalWireModel,
    SafeSearchCorrelation,
    SourceLocation,
)

EvidenceKind = Literal["text", "table", "formula", "image", "chart", "code", "auxiliary"]
Cursor = Annotated[str, Field(min_length=1, max_length=512, pattern=r"^[A-Za-z0-9_-]+$")]
VerbatimText = Annotated[str, StringConstraints(strip_whitespace=False, max_length=16_000)]


class EvidenceReadTarget(RetrievalWireModel):
    kind: Literal["evidence"]
    locator: EvidenceLocator
    text_offset: int = Field(default=0, ge=0, le=1_000_000)


class LocationReadTarget(RetrievalWireModel):
    kind: Literal["location"]
    document_id: UUID
    location: SourceLocation
    block_kind: EvidenceKind | None = None


class PrintedPageReadTarget(RetrievalWireModel):
    kind: Literal["printed_page"]
    document_id: UUID
    label: str = Field(min_length=1, max_length=80)


ReadTarget = Annotated[
    EvidenceReadTarget | LocationReadTarget | PrintedPageReadTarget,
    Field(discriminator="kind"),
]


class ReadRequest(RetrievalWireModel):
    correlation: SafeSearchCorrelation
    targets: tuple[ReadTarget, ...] = Field(min_length=1, max_length=16)
    blocks_per_target: int = Field(default=8, ge=1, le=20)
    include_visual: bool = False
    include_relations: bool = False


class VisualEvidenceReference(RetrievalWireModel):
    canonical_revision_id: UUID
    representation_id: UUID
    location: SourceLocation
    mime_type: Literal["image/png"]
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(gt=0)


class VisualReadRequest(RetrievalWireModel):
    correlation: SafeSearchCorrelation
    visual: VisualEvidenceReference


class EvidenceBlock(RetrievalWireModel):
    locator: EvidenceLocator
    kind: EvidenceKind
    text: VerbatimText = Field(repr=False)
    text_format: TextFormat | None
    text_offset: int = Field(ge=0)
    next_text_offset: int | None = Field(default=None, ge=0)
    native_structure: tuple[JsonValue, ...] = Field(default=(), max_length=32, repr=False)
    native_structure_complete: bool = True
    captions: tuple[VerbatimText, ...] = Field(default=(), max_length=12, repr=False)
    footnotes: tuple[VerbatimText, ...] = Field(default=(), max_length=12, repr=False)
    annotations_complete: bool = True
    relations: tuple[EvidenceLocator, ...] = Field(default=(), max_length=12)
    declared_locations: tuple[SourceLocation, ...] = Field(default=(), max_length=32)
    declared_locations_complete: bool = True


class ReadItem(RetrievalWireModel):
    status: Literal["ok", "unavailable", "ambiguous", "partial", "budget_exhausted"]
    blocks: tuple[EvidenceBlock, ...] = Field(default=(), max_length=20)
    visuals: tuple[VisualEvidenceReference, ...] = Field(default=(), max_length=12)
    page_candidates: tuple[PageLocation, ...] = Field(default=(), max_length=20)
    gaps: tuple[str, ...] = Field(default=(), max_length=32)


class ReadResult(RetrievalWireModel):
    items: tuple[ReadItem, ...] = Field(max_length=16)


class ChunkAddress(RetrievalWireModel):
    canonical_revision_id: UUID
    source_revision_id: UUID
    chunk_id: UUID


class ChunkReadTarget(ChunkAddress):
    start: int = Field(default=0, ge=0)
    end: int | None = Field(default=None, ge=1)
    quote: VerbatimText | None = None

    @model_validator(mode="after")
    def ordered_span(self) -> ChunkReadTarget:
        if (
            self.end is not None
            and self.end <= self.start
            or self.quote is not None
            and self.end is None
        ):
            raise ValueError("invalid original text range")
        return self


class ChunkReadRequest(RetrievalWireModel):
    correlation: SafeSearchCorrelation
    targets: tuple[ChunkReadTarget, ...] = Field(min_length=1, max_length=12)
    neighbors: bool = False
    visuals: bool = False


class ChunkTableSpan(RetrievalWireModel):
    """The overlap of a canonical table with the returned chunk text."""

    locator: EvidenceLocator
    start: int = Field(ge=0, description="Offset relative to the returned text")
    end: int = Field(ge=1, description="Exclusive offset relative to the returned text")


class OriginalChunkView(ChunkAddress):
    knowledge_base_id: UUID
    document_id: UUID
    document_name: str | None = Field(default=None, max_length=255)
    text: VerbatimText
    text_format: TextFormat
    start: int
    end: int
    next_text_offset: int | None = None
    original: bool
    locators: tuple[EvidenceLocator, ...]
    source_locations: tuple[SourceLocation, ...]
    table_spans: tuple[ChunkTableSpan, ...] = ()
    visual_targets: tuple[EvidenceLocator, ...] = ()
    visuals: tuple[VisualEvidenceReference, ...] = ()


class ChunkReadItem(RetrievalWireModel):
    address: ChunkAddress
    primary: OriginalChunkView | None = None
    neighbors: tuple[OriginalChunkView, ...] = ()


class ChunkReadResult(RetrievalWireModel):
    items: tuple[ChunkReadItem, ...]


class DocumentArtifactsRequest(RetrievalWireModel):
    correlation: SafeSearchCorrelation
    canonical_revision_id: UUID
    source_revision_id: UUID
    kind: CompilationKind | None = None
    record_ids: tuple[UUID, ...] = Field(default=(), max_length=100)
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=30, ge=1, le=100)


class DocumentArtifactRecord(RetrievalWireModel):
    kind: CompilationKind
    record: CompilationRecord


class DocumentArtifactsPage(RetrievalWireModel):
    kinds: tuple[CompilationKind, ...]
    items: tuple[DocumentArtifactRecord, ...]
    next_offset: int | None = None


class BrowseRequest(RetrievalWireModel):
    correlation: SafeSearchCorrelation
    kind: Literal["bases", "documents", "sections", "blocks", "table_rows", "count"]
    base_id: UUID | None = None
    document_id: UUID | None = None
    block_kind: EvidenceKind | None = None
    location: SourceLocation | None = None
    table: EvidenceLocator | None = None
    page_size: int = Field(default=20, ge=1, le=50)
    cursor: Cursor | None = None

    @model_validator(mode="after")
    def exact_query_shape(self) -> BrowseRequest:
        if self.kind in {"sections", "blocks"} and self.document_id is None:
            raise ValueError("document enumeration requires document identity")
        if self.kind == "table_rows":
            if self.table is None or any(
                value is not None
                for value in (self.base_id, self.document_id, self.block_kind, self.location)
            ):
                raise ValueError("table rows require a single exact table locator")
        elif self.table is not None:
            raise ValueError("table locator is limited to table enumeration")
        if self.kind in {"bases", "documents"} and (
            self.block_kind is not None or self.location is not None
        ):
            raise ValueError("content filters require block enumeration")
        if self.kind == "count" and self.cursor is not None:
            raise ValueError("aggregate requests have no cursor")
        return self


class BrowseBase(RetrievalWireModel):
    kind: Literal["base"]
    id: UUID
    name: str = Field(max_length=120)


class BrowseDocument(RetrievalWireModel):
    kind: Literal["document"]
    id: UUID
    base_id: UUID
    name: str = Field(max_length=255)


class BrowseBlock(RetrievalWireModel):
    kind: Literal["block"]
    locator: EvidenceLocator
    block_kind: EvidenceKind
    section_path: tuple[str, ...] = Field(default=(), max_length=24)


class BrowseTableRow(RetrievalWireModel):
    kind: Literal["table_row"]
    row_number: int = Field(ge=1)
    cells: tuple[VerbatimText, ...] = Field(max_length=128, repr=False)
    cells_complete: bool = True


BrowseEntry = Annotated[
    BrowseBase | BrowseDocument | BrowseBlock | BrowseTableRow,
    Field(discriminator="kind"),
]


class BrowseResult(RetrievalWireModel):
    status: Literal["ok", "unavailable", "partial"]
    entries: tuple[BrowseEntry, ...] = Field(default=(), max_length=50)
    next_cursor: Cursor | None = None
    exhausted: bool = False
    coverage: Literal["verified", "partial", "unknown"]
    observed_count: int | None = Field(default=None, ge=0)
    count_unit: Literal["canonical_evidence"] | None = None
    gaps: tuple[str, ...] = Field(default=(), max_length=32)


class ImageQueryReference(RetrievalWireModel):
    attachment_id: UUID
    scope: AttachmentScope


class SearchQuery(RetrievalWireModel):
    text: str = Field(default="", max_length=1024, repr=False)
    exact_terms: tuple[Annotated[str, Field(min_length=1, max_length=128)], ...] = Field(
        default=(), max_length=12
    )
    location: SourceLocation | None = None
    document_id: UUID | None = None
    kinds: tuple[EvidenceKind, ...] = Field(default=(), max_length=7)


class SearchRequest(RetrievalWireModel):
    correlation: SafeSearchCorrelation
    queries: tuple[SearchQuery, ...] = Field(min_length=1, max_length=8)
    image: ImageQueryReference | None = None
    limit: int = Field(default=12, ge=1, le=30)

    @model_validator(mode="after")
    def validate_query_input(self) -> SearchRequest:
        if self.image is None and any(
            not (query.text or query.exact_terms or query.location) for query in self.queries
        ):
            raise ValueError("search requires text, an exact target, or an authorized image")
        return self


class SearchHit(RetrievalWireModel):
    locator: EvidenceLocator
    knowledge_base_id: UUID
    document_id: UUID
    document_name: str = Field(max_length=255)
    kind: EvidenceKind
    excerpt: str = Field(max_length=2000, repr=False)
    branches: tuple[Literal["lexical", "text_dense", "visual_dense", "exact"], ...] = Field(
        min_length=1, max_length=4
    )
    query_indices: tuple[Annotated[int, Field(ge=0, lt=8)], ...] = Field(min_length=1, max_length=8)
    visuals: tuple[VisualEvidenceReference, ...] = Field(default=(), max_length=4)


class SearchBranchIssue(RetrievalWireModel):
    query_index: int = Field(ge=0, lt=8)
    branch: Literal[
        "lexical", "text_dense", "visual_dense", "exact", "text_rerank", "visual_rerank"
    ]
    code: Literal["unavailable", "timeout", "unsupported", "incomplete"]


class SearchResult(RetrievalWireModel):
    status: Literal["ok", "no_evidence", "partial"]
    hits: tuple[SearchHit, ...] = Field(max_length=30)
    branch_issues: tuple[SearchBranchIssue, ...] = Field(default=(), max_length=48)
    gaps: tuple[str, ...] = Field(default=(), max_length=32)

    @model_validator(mode="after")
    def validate_result(self) -> SearchResult:
        if (self.status == "ok" and not self.hits) or (
            self.status == "no_evidence" and (self.hits or self.branch_issues or self.gaps)
        ):
            raise ValueError("search outcome disagrees with returned evidence")
        if self.status != "partial" and (self.branch_issues or self.gaps):
            raise ValueError("search gaps require an explicit partial outcome")
        if len(
            {(hit.locator.canonical_revision_id, hit.locator.block_id) for hit in self.hits}
        ) != len(self.hits):
            raise ValueError("search evidence must be deduplicated")
        return self
