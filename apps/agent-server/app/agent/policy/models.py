from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

TaskClass = Literal[
    "general_chat",
    "current_lookup",
    "status_query",
    "knowledge_query",
    "software_read",
    "software_write",
    "software_execute",
    "software_export",
    "research",
    "workspace_file",
    "composite_workflow",
    "unknown",
]


class ToolBudget(BaseModel):
    maxToolCalls: int = Field(ge=0)
    maxCallsPerTool: dict[str, int] = Field(default_factory=dict)
    allowQueryRewrite: bool = False


class FailurePolicy(BaseModel):
    networkError: Literal["stop", "retry_once", "fallback"] = "stop"
    providerStopped: Literal["stop", "ask_user"] = "stop"
    validationError: Literal["return_error", "ask_user"] = "return_error"
    unexpectedError: Literal["return_error", "raise"] = "return_error"


class ApprovalPolicy(BaseModel):
    requiresApproval: bool


class RoutePolicy(BaseModel):
    route: Literal["deterministic", "deep_agent", "workflow_or_deep_agent", "ask_user"]
    workflow: str | None = None


class HarnessPolicy(BaseModel):
    allowedDomains: list[str]
    allowedActions: list[str]
    allowedRisks: list[str]
    toolBudget: ToolBudget
    failurePolicy: FailurePolicy
    approvalPolicy: ApprovalPolicy
    routePolicy: RoutePolicy


class HarnessPolicySet(BaseModel):
    version: int = 1
    policies: dict[TaskClass, HarnessPolicy]
