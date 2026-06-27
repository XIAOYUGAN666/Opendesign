from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ModelId = Literal[
    "openai:gpt-5.4-2026-03-05",
    "openai:gpt-5.4-mini-2026-03-17",
    "openai:gpt-5.4-nano-2026-03-17",
    "deepseek:deepseek-v4-flash",
    "deepseek:deepseek-v4-pro",
]

ReasoningEffort = Literal["none", "low", "medium", "high", "xhigh", "max"]


class MainlineRuntimeContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: ModelId | None = None
    reasoning_effort: ReasoningEffort | None = None
    current_date: str | None = None
    timezone: str = "Asia/Shanghai"
    locale: str = "zh-CN"
    user_id: str | None = None
    tenant_id: str | None = None
    project_id: str | None = None
    workspace_id: str | None = None
    thread_id: str | None = None
    user_role: str | None = None
    active_document_id: str | None = None
    selection_summary: str | None = None
    enabled_mcp_servers: tuple[str, ...] = ()
    feature_flags: tuple[str, ...] = ()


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


class MainlineArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    known_facts: list[str] = Field(default_factory=list)
    missing_facts: list[str] = Field(default_factory=list)
    assumptions: list[Assumption] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    plan: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    approval_required_actions: list[str] = Field(default_factory=list)
    next_actions: list[str] = Field(default_factory=list)
