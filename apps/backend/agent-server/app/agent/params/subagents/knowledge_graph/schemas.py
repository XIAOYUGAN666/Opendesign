from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ResearchEvidence(BaseModel):
    source: str
    chunk_ids: list[str] = Field(default_factory=list)
    entity_ids: list[str] = Field(default_factory=list)
    excerpt: str


class ResearchAttempts(BaseModel):
    agent_model_calls: int = 0
    cypher_model_calls: int = 0
    tool_calls: int = 0
    provider_retries: int | None = None


class ResearchResult(BaseModel):
    status: Literal[
        "success",
        "partial",
        "no_evidence",
        "unavailable",
        "budget_exhausted",
        "timeout",
    ]
    answer: str
    evidence: list[ResearchEvidence] = Field(default_factory=list)
    tools_used: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    termination_reason: str
    attempts: ResearchAttempts = Field(default_factory=ResearchAttempts)
    elapsed_ms: int = 0


class ToolResult(BaseModel):
    status: Literal["success", "no_evidence", "unavailable", "timeout"]
    tool: str
    answer: str
    evidence: list[ResearchEvidence] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    error_code: str | None = None


class GraphQueryToolResult(ToolResult):
    records: list[dict[str, object]] = Field(default_factory=list)
    cypher: str | None = None
