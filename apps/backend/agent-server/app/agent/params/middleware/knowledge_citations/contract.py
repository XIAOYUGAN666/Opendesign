from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.agent.params.subagents.knowledge_researcher.schemas import RetrievalBranch


class CitationWireModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, alias_generator=to_camel, populate_by_name=True
    )


SnapshotId = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
EvidenceId = Annotated[str, Field(pattern=r"^E[1-9][0-9]*$")]


class KnowledgeCitationV1(CitationWireModel):
    evidence_id: EvidenceId
    knowledge_base_id: UUID
    knowledge_base_name: str = Field(min_length=1, max_length=120)
    document_id: UUID
    document_name: str = Field(min_length=1, max_length=255)
    version_id: UUID
    point_id: UUID
    point_kind: str = Field(min_length=1, max_length=40)
    page_index: int | None = Field(default=None, ge=0)
    page_range: tuple[int, int] | None = None
    excerpt: str = Field(max_length=2000)
    retrieval_branches: tuple[RetrievalBranch, ...]
    has_visual: bool


class KnowledgeCitationsV1(CitationWireModel):
    schema_version: Literal[1] = 1
    task_tool_call_id: str = Field(min_length=1, max_length=512)
    snapshot_id: SnapshotId
    citations: tuple[KnowledgeCitationV1, ...]
