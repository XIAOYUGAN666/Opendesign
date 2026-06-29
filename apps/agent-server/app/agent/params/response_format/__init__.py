from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Assumption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim: str
    source: Literal[
        "thread_state",
        "skill",
        "file",
        "memory",
        "tool",
        "retriever",
        "engineering_default",
    ]
    why_used: str
    confidence: Literal["low", "medium", "high"]
    risk: str
    needs_verification: bool = True


class Citation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str
    locator: str | None = None
    quote: str | None = None
    confidence: Literal["low", "medium", "high"] = "medium"


class AgentArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    known_facts: list[str] = Field(default_factory=list)
    missing_facts: list[str] = Field(default_factory=list)
    assumptions: list[Assumption] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    plan: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    approval_required_actions: list[str] = Field(default_factory=list)
    next_actions: list[str] = Field(default_factory=list)
