from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel

from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    BrowseResult,
    EvidenceLocator,
    SafeSearchCorrelation,
    VisualEvidenceReference,
)

KNOWLEDGE_DEPENDENCIES = "knowledge_dependencies"
KNOWLEDGE_SOURCE_REVIEW = "knowledge_source_review"


class KnowledgeSourceReview(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, alias_generator=to_camel)
    task_tool_call_id: str = Field(min_length=1, max_length=256)
    status: Literal["verified", "revoked", "recheck_required"]


class EvidenceQuote(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    locator: EvidenceLocator
    text: str = Field(min_length=1, max_length=1200, repr=False)


class KnowledgeCatalogPage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal["bases", "documents", "count"]
    result: BrowseResult


class KnowledgeDraft(BaseModel):
    """The model proposes findings and citations from the current research tools."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    answer: str = Field(min_length=1, max_length=6000)
    requirements: tuple[Annotated[str, Field(min_length=1, max_length=500)], ...] = Field(
        default=(), max_length=8
    )
    citations: tuple[EvidenceLocator, ...] = Field(default=(), max_length=24)
    quotes: tuple[EvidenceQuote, ...] = Field(default=(), max_length=12)
    catalog_only: bool = False
    gaps: tuple[Annotated[str, Field(min_length=1, max_length=500)], ...] = Field(
        default=(), max_length=12
    )


class KnowledgeContext(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, alias_generator=to_camel, populate_by_name=True
    )
    kind: Literal["knowledge_context"]
    status: Literal["verified", "partial", "unavailable"]
    answer: str = Field(min_length=1, max_length=6000, repr=False)
    context_id: UUID | None = None
    correlation: SafeSearchCorrelation | None = None
    expires_at: AwareDatetime | None = None
    requirements: tuple[str, ...] = Field(default=(), max_length=8)
    citations: tuple[EvidenceLocator, ...] = Field(default=(), max_length=12)
    quotes: tuple[EvidenceQuote, ...] = Field(default=(), max_length=12)
    catalog: tuple[KnowledgeCatalogPage, ...] = Field(default=(), max_length=4)
    visuals: tuple[VisualEvidenceReference, ...] = Field(default=(), max_length=3)
    pending_citations: tuple[EvidenceLocator, ...] = Field(default=(), max_length=12)
    pending_visuals: tuple[VisualEvidenceReference, ...] = Field(default=(), max_length=12)
    gaps: tuple[str, ...] = Field(default=(), max_length=16)

    @model_validator(mode="after")
    def evidence_requires_lease(self) -> KnowledgeContext:
        bound = bool(self.context_id and self.correlation and self.expires_at and (self.citations or self.catalog))
        if self.status == "unavailable":
            if (
                self.context_id or self.correlation or self.expires_at or self.citations
                or self.quotes or self.visuals or self.pending_citations or self.pending_visuals or self.catalog
            ):
                raise ValueError("unavailable research cannot deliver evidence")
        elif not bound:
            raise ValueError("knowledge delivery requires a validated research context")
        return self
