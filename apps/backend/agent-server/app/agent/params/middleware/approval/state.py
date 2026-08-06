from __future__ import annotations

from typing import NotRequired

from langchain.agents.middleware import AgentState

from app.agent.params.context_schema.types import ApprovalMode
from app.agent.params.middleware.approval.types import (
    ApprovalEvaluation,
    HumanApprovalResolution,
    TaskGrant,
)


class ApprovalMiddlewareState(AgentState):
    task_approval_mode: NotRequired[ApprovalMode]
    active_run_approval_mode: NotRequired[ApprovalMode]
    task_approval_grants: NotRequired[list[TaskGrant]]
    approval_evaluations: NotRequired[list[ApprovalEvaluation]]
    human_approval_resolutions: NotRequired[list[HumanApprovalResolution]]
    auto_review_failure_streak: NotRequired[int]
    auto_degraded: NotRequired[bool]
