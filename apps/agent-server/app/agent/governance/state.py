from __future__ import annotations

from typing import Annotated, Any, TypedDict

from langgraph.graph.message import add_messages

from app.agent.governance.capability_detection import RequiredCapability
from app.agent.policy.models import HarnessPolicy


class GovernanceState(TypedDict, total=False):
    messages: Annotated[list[Any], add_messages]
    runtimeContext: object
    taskClass: str
    classificationReason: str
    requiredCapabilities: list[RequiredCapability]
    policy: HarnessPolicy
    visibleToolNames: list[str]
    hiddenToolsWithReasons: list[dict[str, str]]
    workflowProfile: str | None
    route: str
    toolCallCounts: dict[str, int]
    approvalSummary: dict[str, Any]
    errorClass: str | None
    providerRuntimeRevision: int
    trace: dict[str, Any]
    finalResponse: str
