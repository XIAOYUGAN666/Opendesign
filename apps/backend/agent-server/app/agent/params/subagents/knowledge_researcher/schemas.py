from __future__ import annotations

import base64
import binascii
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel

from app.agent.params.subagents.knowledge_researcher.config import LIMITS


class SearchWireModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, alias_generator=to_camel, populate_by_name=True
    )


SnapshotId = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
SafeId = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")]
RetrievalBranch = Literal["text_dense", "text_sparse", "multimodal_dense"]
VisualMime = Literal["image/png", "image/jpeg", "image/webp"]


class SafeCorrelation(SearchWireModel):
    thread_id: UUID | None = None
    run_id: UUID | None = None
    task_tool_call_id: SafeId | None = None


class SafeEvidence(SearchWireModel):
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
    mime_type: VisualMime | None = None
    has_visual: bool = False
    retrieval_branches: tuple[RetrievalBranch, ...] = ()

    @model_validator(mode="after")
    def ordered_source_pages(self) -> SafeEvidence:
        if self.page_range is not None:
            first, last = self.page_range
            if (
                first < 0
                or last < first
                or (self.page_index is not None and not first <= self.page_index <= last)
            ):
                raise ValueError("invalid evidence page range")
        return self


class VisualPart(SearchWireModel):
    evidence_key: str = Field(min_length=1, max_length=128)
    mime_type: VisualMime
    data_base64: str = Field(min_length=1, repr=False)

    @model_validator(mode="after")
    def bounded_base64(self) -> VisualPart:
        value = self.data_base64
        if len(value) > ((LIMITS.max_visual_bytes_each + 2) // 3) * 4:
            raise ValueError("visual data exceeds the private budget")
        try:
            decoded = base64.b64decode(value, validate=True)
        except binascii.Error as error:
            raise ValueError("invalid visual encoding") from error
        if not decoded or len(decoded) > LIMITS.max_visual_bytes_each:
            raise ValueError("visual data exceeds the private budget")
        valid_signature = (
            (self.mime_type == "image/png" and decoded.startswith(b"\x89PNG\r\n\x1a\n"))
            or (self.mime_type == "image/jpeg" and decoded.startswith(b"\xff\xd8\xff"))
            or (
                self.mime_type == "image/webp"
                and len(decoded) >= 12
                and decoded[:4] == b"RIFF"
                and decoded[8:12] == b"WEBP"
            )
        )
        if not valid_signature:
            raise ValueError("visual MIME mismatch")
        return self


class RetrievalDiagnostics(SearchWireModel):
    candidate_count: int = Field(ge=0)
    returned_count: int = Field(ge=0)
    snapshot_attempt_count: int = Field(ge=0, le=2)


class KnowledgeSearchResponse(SearchWireModel):
    status: Literal["success", "no_evidence", "partial"]
    snapshot_id: SnapshotId
    resolved_knowledge_base_ids: tuple[UUID, ...]
    evidence: tuple[SafeEvidence, ...]
    visual_parts: tuple[VisualPart, ...] = Field(repr=False)
    limitations: tuple[str, ...]
    diagnostics: RetrievalDiagnostics

    @model_validator(mode="after")
    def validate_relationships(self) -> KnowledgeSearchResponse:
        base_ids = set(self.resolved_knowledge_base_ids)
        if len(base_ids) != len(self.resolved_knowledge_base_ids):
            raise ValueError("non-canonical resolved scope")
        keys = {item.evidence_key for item in self.evidence}
        if len(keys) != len(self.evidence):
            raise ValueError("duplicate evidence")
        if any(item.knowledge_base_id not in base_ids for item in self.evidence):
            raise ValueError("evidence outside resolved scope")
        by_key = {item.evidence_key: item for item in self.evidence}
        if len(self.visual_parts) > LIMITS.max_visual_count:
            raise ValueError("too many visual parts")
        if sum(len(base64.b64decode(part.data_base64)) for part in self.visual_parts) > LIMITS.max_visual_bytes_total:
            raise ValueError("visual total exceeds budget")
        if len({part.evidence_key for part in self.visual_parts}) != len(self.visual_parts):
            raise ValueError("duplicate visual part")
        for part in self.visual_parts:
            evidence = by_key.get(part.evidence_key)
            if evidence is None or not evidence.has_visual or evidence.mime_type != part.mime_type:
                raise ValueError("visual part has no matching evidence")
        if self.diagnostics.returned_count != len(self.evidence):
            raise ValueError("returned count mismatch")
        if self.status == "no_evidence" and self.evidence:
            raise ValueError("no-evidence status includes evidence")
        if self.status == "success" and not self.evidence:
            raise ValueError("success status has no evidence")
        return self


class ResearchAttempts(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    logical_searches: int = Field(ge=0, le=3)
    physical_searches: int = Field(ge=0, le=6)
    model_calls: int = Field(ge=0, le=4)


class KnowledgeResearchDraft(BaseModel):
    """Only claims the model can actually make from visible evidence text."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    status: Literal["success", "partial", "no_evidence", "failed", "stopped"]
    answer: str = Field(max_length=12_000, repr=False)
    cited_evidence_ids: tuple[str, ...]
    limitations: tuple[str, ...]
    termination_reason: str = Field(min_length=1, max_length=80)


class KnowledgeResearchResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: Literal["success", "partial", "no_evidence", "failed", "stopped"]
    answer: str = Field(max_length=12_000, repr=False)
    cited_evidence_ids: tuple[str, ...]
    # The model cannot see ToolMessage.artifact. These four authority fields
    # are optional in ToolStrategy and reconstructed after the run.
    evidence: tuple[SafeEvidence, ...] = ()
    limitations: tuple[str, ...]
    termination_reason: str = Field(min_length=1, max_length=80)
    snapshot_id: SnapshotId | None = None
    attempts: ResearchAttempts = Field(default_factory=lambda: ResearchAttempts(
        logical_searches=0, physical_searches=0, model_calls=0
    ))
    elapsed_ms: int = Field(default=0, ge=0, le=180_000)
