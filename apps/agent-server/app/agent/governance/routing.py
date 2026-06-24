from __future__ import annotations

from pydantic import BaseModel

from app.agent.capabilities.models import CapabilityRegistry
from app.agent.governance.capability_detection import RequiredCapability
from app.agent.policy.models import HarnessPolicy, TaskClass
from app.agent.workflows.models import WorkflowProfile, WorkflowRegistry


def select_route(task_class: str) -> str:
    if task_class == "status_query":
        return "provider_status"
    if task_class == "current_lookup":
        return "current_lookup"
    return "deep_agent"


class WorkflowSelection(BaseModel):
    route: str
    workflowProfile: str | None = None
    reason: str
    errorClass: str | None = None


def select_workflow_profile(
    *,
    task_class: TaskClass,
    required_capabilities: list[RequiredCapability],
    policy: HarnessPolicy,
    workflows: WorkflowRegistry,
    capabilities: CapabilityRegistry,
) -> WorkflowSelection:
    explicit_workflow = policy.routePolicy.workflow
    if explicit_workflow:
        try:
            workflow = workflows.by_id(explicit_workflow)
        except KeyError:
            return _fallback(policy, "explicit policy workflow not found")
        return _select_if_available(
            workflow,
            required_capabilities,
            capabilities,
            "explicit policy workflow",
        )

    workflow = workflows.by_task_class(task_class)
    if workflow is not None:
        return _select_if_available(
            workflow,
            required_capabilities,
            capabilities,
            "exact task class workflow",
        )

    return _fallback(policy, "no workflow matched")


def _select_if_available(
    workflow: WorkflowProfile,
    required_capabilities: list[RequiredCapability],
    capabilities: CapabilityRegistry,
    reason: str,
) -> WorkflowSelection:
    if not _capabilities_available(required_capabilities, capabilities):
        return WorkflowSelection(
            route="ask_user",
            workflowProfile=None,
            reason=f"{reason}: capability unavailable",
            errorClass="capability_unavailable",
        )
    return WorkflowSelection(
        route=workflow.workflowId,
        workflowProfile=workflow.workflowId,
        reason=reason,
    )


def _fallback(policy: HarnessPolicy, reason: str) -> WorkflowSelection:
    if policy.routePolicy.route in ("deep_agent", "workflow_or_deep_agent"):
        return WorkflowSelection(route="deep_agent", reason=f"{reason}: deep_agent allowed")
    return WorkflowSelection(route="ask_user", reason=f"{reason}: ask_user")


def _capabilities_available(
    required_capabilities: list[RequiredCapability],
    capabilities: CapabilityRegistry,
) -> bool:
    for required in required_capabilities:
        if not any(
            capability.domain == required.domain
            and set(required.actions).issubset(set(capability.actions))
            for capability in capabilities.capabilities
        ):
            return False
    return True
