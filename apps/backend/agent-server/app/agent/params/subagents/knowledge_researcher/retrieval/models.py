from __future__ import annotations

import json
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    DocumentLocation,
    ImageLocation,
    PageLocation,
    SheetLocation,
    SlideLocation,
    UnknownLocation,
    WebLocation,
)

RecallMode = Literal["hybrid", "lexical", "semantic"]
Query = Annotated[str, Field(min_length=1, max_length=2000)]
FailureCode = Literal[
    "qdrant_unavailable", "embedding_unavailable", "rerank_unavailable"
]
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


def location_labels(locations: list[dict]) -> list[dict]:
    labels = {}
    for location in locations:
        label = {key: value for key, value in location.items() if value is not None
                 and (key != "region" or location["kind"] != "page")}
        labels[json.dumps(label, sort_keys=True)] = label
    return list(labels.values())


class RetrievalModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


class SearchTarget(RetrievalModel):
    knowledge_base_ids: tuple[UUID, ...] = Field(default=(), max_length=100)
    document_ids: tuple[UUID, ...] = Field(default=(), max_length=500)


class SearchInput(RetrievalModel):
    queries: tuple[Query, ...] = Field(min_length=1, max_length=5)
    target: SearchTarget = Field(default_factory=SearchTarget)
    group_by_document: bool = False
    limit: int = Field(default=12, ge=1, le=100)
    minimum_score: float | None = Field(default=None, allow_inf_nan=False)


class LocatedChunk(RetrievalModel):
    point_id: UUID
    chunk_id: UUID
    knowledge_base_id: UUID
    document_id: UUID
    source_revision_id: UUID
    canonical_revision_id: UUID
    document_name: str
    section_path: tuple[str, ...] = ()
    source_locations: tuple[SourceLocation, ...] = ()
    block_type: tuple[str, ...] = ()
    ordinal: int = 0
    excerpt: str = ""
    score: float | None = None
    library_rank: int = 1


class RetrievalFailure(RetrievalModel):
    knowledge_base_id: UUID | None = None
    code: FailureCode


class RetrievalResult(RetrievalModel):
    query: str
    hits: tuple[LocatedChunk, ...]
    failures: tuple[RetrievalFailure, ...] = ()
    status: Literal["complete", "partial", "unavailable"] = "complete"


class IntegerRange(RetrievalModel):
    first: int = Field(ge=1)
    last: int = Field(ge=1)

    @model_validator(mode="after")
    def ordered(self) -> IntegerRange:
        if self.first > self.last:
            raise ValueError("invalid range order")
        return self


class ExactLocation(RetrievalModel):
    target: SearchTarget = Field(default_factory=SearchTarget)
    document_name: Query | None = Field(default=None, description="仅填已知的完整文件名及扩展名；简称留空，通过命中的 document_name 核对")
    point_ids: tuple[UUID, ...] = Field(default=(), max_length=100)
    chunk_id: UUID | None = None
    canonical_revision_id: UUID | None = None
    standard_number: Query | None = None
    clause_number: Query | None = None
    physical_pages: IntegerRange | None = None
    printed_label: Query | None = None
    sheet_name: Query | None = None
    rows: IntegerRange | None = None
    columns: IntegerRange | None = None
    section_title: Query | None = None
    slide_number: int | None = Field(default=None, ge=1)
    block_type: Query | None = Field(default=None, description="块类型，例如 image、table、text、formula。图号和表号填入 section_title")

    @model_validator(mode="after")
    def require_locator(self) -> ExactLocation:
        if not any(
            getattr(self, key)
            for key in type(self).model_fields
            if key not in {"target", "document_name"}
        ):
            raise ValueError("supply a source locator")
        return self


class ScanContinuation(RetrievalModel):
    offsets: dict[UUID, UUID | None] = Field(default_factory=dict)
    snapshot_id: UUID
    request_key: str


class GrepInput(RetrievalModel):
    pattern: Annotated[
        str, StringConstraints(min_length=1, max_length=1000, strip_whitespace=False)
    ]
    target: SearchTarget = Field(default_factory=SearchTarget)
    candidate_query: Query | None = None
    case_sensitive: bool = False
    scan_limit: int = Field(default=1000, ge=25, le=5000)
    continuation: ScanContinuation | None = None


class GrepMatch(RetrievalModel):
    hit: LocatedChunk
    start: int
    end: int
    match: str


class GrepResult(RetrievalModel):
    matches: tuple[GrepMatch, ...]
    checked_chunks: int
    covered_library_ids: tuple[UUID, ...]
    complete: bool
    mode: Literal["all", "bm25_candidates"]
    failures: tuple[RetrievalFailure, ...] = ()
    continuation: ScanContinuation | None = None
