from __future__ import annotations

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.modules.knowledge.ingestion.compilation import CompilationKind
from src.modules.knowledge.provider_policy import DEFAULT_GENERATION_MODEL
from src.modules.knowledge.retrieval.contracts import SourceLocation

DatePrecision = Literal["day", "month", "year", "unresolved"]
RecordRole = Literal[
    "section",
    "summary",
    "entity",
    "relation",
    "branch",
    "event",
    "sequence",
    "wiki_section",
    "claim",
]
_ROLES: dict[CompilationKind, frozenset[RecordRole]] = {
    "page_index": frozenset({"section"}),
    "tree": frozenset({"summary"}),
    "graph": frozenset({"entity", "relation"}),
    "mindmap": frozenset({"branch"}),
    "timeline": frozenset({"event", "sequence"}),
    "wiki": frozenset({"wiki_section"}),
    "claims": frozenset({"claim"}),
}
Title = Annotated[str, Field(min_length=1, max_length=400)]
Body = Annotated[str, Field(max_length=20_000)]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class CompilationTemplate(Contract):
    kind: CompilationKind
    model: Annotated[str, Field(min_length=1, max_length=100)] = DEFAULT_GENERATION_MODEL
    prompt: Annotated[str, Field(max_length=8000, repr=False)] = ""
    language: Annotated[str, Field(min_length=1, max_length=32)] = "中文"
    context_tokens: int = Field(default=16_384, ge=2048, le=131_072)


class CompilationPlan(Contract):
    templates: tuple[CompilationTemplate, ...] = Field(default=(), max_length=7)
    compiler_version: Literal["ragflow-e2a3e29"] = "ragflow-e2a3e29"

    @model_validator(mode="after")
    def unique(self) -> CompilationPlan:
        if len({item.kind for item in self.templates}) != len(self.templates):
            raise ValueError("duplicate compilation template")
        return self


class CompilationSource(Contract):
    knowledge_base_id: UUID
    document_id: UUID
    source_revision_id: UUID
    canonical_revision_id: UUID
    chunk_id: UUID
    locations: tuple[SourceLocation, ...]
    start: int | None = Field(default=None, ge=0)
    end: int | None = Field(default=None, gt=0)
    quote: str | None = Field(default=None, repr=False)

    @model_validator(mode="after")
    def exact_range(self) -> CompilationSource:
        if self.quote is not None:
            if self.start is None or self.end is None or self.end - self.start != len(self.quote):
                raise ValueError("incomplete original quote range")
        elif self.start is not None or self.end is not None:
            raise ValueError("source range requires original quote")
        return self


class CompilationRecord(Contract):
    id: UUID
    role: RecordRole
    key: Title
    title: Title
    text: Body = Field(default="", repr=False)
    ordinal: int = Field(ge=0)
    parent_id: UUID | None = None
    from_id: UUID | None = None
    to_id: UUID | None = None
    category: str | None = Field(default=None, max_length=160)
    date_text: str | None = Field(default=None, max_length=200)
    date_value: date | None = None
    date_precision: DatePrecision | None = None
    slug: str | None = Field(default=None, max_length=200)
    wiki_title: Title | None = Field(default=None, exclude_if=lambda value: value is None)
    related_slugs: tuple[str, ...] = Field(default=(), max_length=200)
    sources: tuple[CompilationSource, ...] = Field(default=(), max_length=200_000)
    verified: bool = False

    @model_validator(mode="after")
    def verify_record(self) -> CompilationRecord:
        if (self.from_id is None) != (self.to_id is None):
            raise ValueError("both edge endpoints are required")
        if self.role in ("relation", "sequence") and self.from_id is None:
            raise ValueError("relationship requires endpoints")
        if (
            self.role == "claim"
            and self.verified
            and not any(source.quote for source in self.sources)
        ):
            raise ValueError("verified claim requires an exact original quote")
        return self


class DocumentProduct(Contract):
    knowledge_base_id: UUID
    document_id: UUID
    source_revision_id: UUID
    canonical_revision_id: UUID
    template: CompilationTemplate
    compiler_version: str
    records: tuple[CompilationRecord, ...]

    @model_validator(mode="after")
    def validate_scope(self) -> DocumentProduct:
        expected = (
            self.knowledge_base_id,
            self.document_id,
            self.source_revision_id,
            self.canonical_revision_id,
        )
        identities = {record.id for record in self.records}
        if len(identities) != len(self.records):
            raise ValueError("duplicate compilation record")
        for record in self.records:
            if record.role not in _ROLES[self.template.kind]:
                raise ValueError("compilation record does not match template")
            if any(
                (
                    source.knowledge_base_id,
                    source.document_id,
                    source.source_revision_id,
                    source.canonical_revision_id,
                )
                != expected
                for source in record.sources
            ):
                raise ValueError("compilation source revision mismatch")
            if any(
                edge is not None and edge not in identities
                for edge in (record.parent_id, record.from_id, record.to_id)
            ):
                raise ValueError("unknown compilation endpoint")
        return self
