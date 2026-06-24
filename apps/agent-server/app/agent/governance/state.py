from __future__ import annotations

from typing import Annotated, Any, TypedDict

from langgraph.graph.message import add_messages

from app.agent.governance.capability_detection import RequiredCapability
from app.agent.policy.models import HarnessPolicy
from app.agent.capabilities.models import CapabilityRegistry
from app.agent.tools.runtime_state import ToolRuntimeState


class GovernanceState(TypedDict, total=False):
    messages: Annotated[list[Any], add_messages]
    runtimeContext: object
    taskClass: str
    classificationReason: str
    requiredCapabilities: list[RequiredCapability]
    policy: HarnessPolicy
    capabilityRegistry: CapabilityRegistry
    toolRuntimeState: ToolRuntimeState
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
    workflowSelectionReason: str
    nodeOrder: list[str]
    queryRewriteCount: int
    executor: Any
    inventory: Any
    toolEvents: list[dict[str, Any]]
    finalInterruptPolicy: dict[str, Any] | None
    interruptDecisions: list[dict[str, Any]]
    approvalEvents: list[dict[str, Any]]
    retrievedSources: list[dict[str, Any]]
    policyId: str
    policyVersion: int | str
