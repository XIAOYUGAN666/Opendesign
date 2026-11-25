from __future__ import annotations

import json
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
from app.agent.params.subagents.knowledge_researcher.retrieval.models import SourceLocation, location_labels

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


class EvidenceContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


Identifier = Annotated[str, Field(min_length=1, max_length=128)]
EvidenceId = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
FactText = Annotated[str, Field(min_length=1, max_length=1000)]


class ResearchItem(EvidenceContract):
    item_id: Identifier
    question: FactText
    priority: Literal["blocking", "supporting"] = "supporting"
    depends_on: tuple[Identifier, ...] = Field(default=(), max_length=12)
    deliverable: Literal["finding", "values", "source_text"] = "finding"


class Finding(EvidenceContract):
    item_id: Identifier
    claim: FactText
    value: int | float | str | None = None
    unit: str | None = Field(default=None, max_length=40)
    conditions: tuple[FactText, ...] = Field(default=(), max_length=8)
    exceptions: tuple[FactText, ...] = Field(default=(), max_length=8)
    evidence_ids: tuple[EvidenceId, ...] = Field(min_length=1, max_length=8)
    calculation_id: EvidenceId | None = None
    source_text_id: EvidenceId | None = Field(default=None, description="原文登记标识由服务端根据精读证据填充。草稿留空。")


class DeliveredSourceText(EvidenceContract):
    id: EvidenceId
    text: str = Field(min_length=1, max_length=128_128)


class EvidenceConflict(EvidenceContract):
    item_id: Identifier
    positions: tuple[Finding, ...] = Field(min_length=2, max_length=6)
    determination: FactText | None = None


class EvidenceGap(EvidenceContract):
    item_id: Identifier
    missing: FactText
    reason: Literal["no_match", "unpublished", "insufficient_evidence", "source_changed", "service_failure", "budget"]
    checked: tuple[FactText, ...] = Field(default=(), max_length=8)
    next_check: FactText | None = None


class EvidenceDraft(EvidenceContract):
    """Proposed findings indexed by the delegated items and verified evidence IDs."""

    items: tuple[Finding, ...] = Field(default=(), max_length=40)
    conflicts: tuple[EvidenceConflict, ...] = Field(default=(), max_length=12)
    gaps: tuple[EvidenceGap, ...] = Field(default=(), max_length=24)


class EvidenceCitation(EvidenceContract):
    evidence_id: EvidenceId
    document_id: UUID
    knowledge_base_id: UUID
    document_name: str
    source_revision_id: UUID
    canonical_revision_id: UUID
    chunk_id: UUID
    start: int
    end: int
    locations: tuple[SourceLocation, ...]
    locators: tuple[EvidenceLocator, ...]
    quote: str | None = Field(default=None, max_length=400)
    revision_label: str | None = None


class DeferredItem(EvidenceContract):
    item_id: Identifier
    description: FactText
    original_run_id: UUID
    original_task_id: Identifier


class KnowledgeDelivery(EvidenceContract):
    kind: Literal["knowledge_delivery"] = "knowledge_delivery"
    outcome: Literal["complete", "partial", "no_evidence", "failed"]
    stop_reason: Identifier
    context_id: UUID | None = None
    correlation: SafeSearchCorrelation | None = None
    expires_at: AwareDatetime | None = None
    items: tuple[Finding, ...] = ()
    citations: tuple[EvidenceCitation, ...] = ()
    conflicts: tuple[EvidenceConflict, ...] = ()
    gaps: tuple[EvidenceGap, ...] = ()
    deferred_items: tuple[DeferredItem, ...] = ()
    source_texts: tuple[DeliveredSourceText, ...] = ()
    next_offset: int | None = Field(default=None, ge=1)

    def model_input_json(self, *, seen_sources: set[str] | None = None) -> str:
        """Parent model view of the delivery. The checkpoint retains the exact original locators."""
        packet = self.model_dump(
            mode="json", by_alias=True, exclude_none=True,
            exclude={
                "context_id": True,
                "correlation": True,
                "expires_at": True,
                "citations": {"__all__": {
                    "locators", "document_id", "knowledge_base_id", "source_revision_id",
                    "canonical_revision_id", "chunk_id", "start", "end",
                }},
            },
        )
        handles = {}
        for citation in packet["citations"]:
            identifier = citation["evidence_id"]
            handle = f"E-{identifier[:16]}"
            handles[identifier] = handle
            citation["evidence_id"] = handle
            citation["locations"] = location_labels(citation["locations"])
        findings = (*packet["items"], *(position for conflict in packet["conflicts"] for position in conflict["positions"]))
        text_handles = {}
        sources = []
        for passage in packet["source_texts"]:
            identifier = passage["id"]
            handle = f"S-{identifier[:16]}"
            text_handles[identifier] = handle
            passage["id"] = handle
            if seen_sources is None or identifier not in seen_sources:
                sources.append(passage)
            if seen_sources is not None:
                seen_sources.add(identifier)
        packet["source_texts"] = sources
        for finding in findings:
            finding["evidence_ids"] = [handles.get(identifier, identifier) for identifier in finding["evidence_ids"]]
            if (identifier := finding.get("source_text_id")) in text_handles:
                finding["source_text_id"] = text_handles[identifier]
        return json.dumps(packet, ensure_ascii=False, separators=(",", ":"))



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
