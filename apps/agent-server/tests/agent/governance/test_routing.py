from app.agent.capabilities.models import Capability, CapabilityRegistry
from app.agent.governance.capability_detection import RequiredCapability
from app.agent.governance.routing import select_route, select_workflow_profile
from app.agent.policy.models import (
    ApprovalPolicy,
    FailurePolicy,
    HarnessPolicy,
    RoutePolicy,
    ToolBudget,
)
from app.agent.workflows.registry import load_default_workflow_registry


def policy(*, route: str = "workflow_or_deep_agent", workflow: str | None = None) -> HarnessPolicy:
    return HarnessPolicy(
        allowedDomains=["web", "system", "engineering_software", "workspace"],
        allowedActions=["read", "create", "update", "execute", "export", "write"],
        allowedRisks=["read", "write", "external_effect"],
        toolBudget=ToolBudget(maxToolCalls=3),
        failurePolicy=FailurePolicy(),
        approvalPolicy=ApprovalPolicy(requiresApproval=False),
        routePolicy=RoutePolicy(route=route, workflow=workflow),
    )


def capabilities(*, include_web: bool = True) -> CapabilityRegistry:
    items = [
        Capability(
            capabilityId="system_status",
            providerId="native",
            domain="system",
            resourceType="runtime_status",
            actions=["read"],
            risks=["read"],
            execution="server",
        ),
        Capability(
            capabilityId="rfem_software",
            providerId="provider-a",
            domain="engineering_software",
            resourceType="desktop_software",
            actions=["read", "create", "update", "execute", "export"],
            risks=["read", "write", "external_effect"],
            execution="mcp",
        ),
        Capability(
            capabilityId="workspace_files",
            providerId="native",
            domain="workspace",
            resourceType="workspace_file",
            actions=["read", "write"],
            risks=["read", "write"],
            execution="server",
        ),
    ]
    if include_web:
        items.append(
            Capability(
                capabilityId="web_search",
                providerId="native",
                domain="web",
                resourceType="external_web",
                actions=["read"],
                risks=["read"],
                execution="server",
            )
        )
    return CapabilityRegistry(capabilities=items)


def test_select_route_keeps_legacy_deterministic_mapping() -> None:
    assert select_route("status_query") == "provider_status"
    assert select_route("current_lookup") == "current_lookup"


def test_selector_honors_explicit_policy_workflow_first() -> None:
    selection = select_workflow_profile(
        task_class="current_lookup",
        required_capabilities=[
            RequiredCapability(domain="workspace", actions=["read", "write"])
        ],
        policy=policy(workflow="workspace_file"),
        workflows=load_default_workflow_registry(),
        capabilities=capabilities(),
    )

    assert selection.route == "workspace_file"
    assert selection.workflowProfile == "workspace_file"
    assert "explicit policy workflow" in selection.reason


def test_selector_uses_exact_task_class_workflow() -> None:
    selection = select_workflow_profile(
        task_class="software_write",
        required_capabilities=[
            RequiredCapability(domain="engineering_software", actions=["create", "update"])
        ],
        policy=policy(),
        workflows=load_default_workflow_registry(),
        capabilities=capabilities(),
    )

    assert selection.route == "software_write"
    assert selection.workflowProfile == "software_write"
    assert selection.errorClass is None


def test_selector_returns_capability_unavailable_without_deep_agent_guessing() -> None:
    selection = select_workflow_profile(
        task_class="current_lookup",
        required_capabilities=[
            RequiredCapability(domain="web", actions=["read"], preferredCapabilityIds=["web_search"])
        ],
        policy=policy(route="workflow_or_deep_agent"),
        workflows=load_default_workflow_registry(),
        capabilities=capabilities(include_web=False),
    )

    assert selection.route == "ask_user"
    assert selection.workflowProfile is None
    assert selection.errorClass == "capability_unavailable"


def test_selector_uses_deep_agent_when_policy_allows_and_no_workflow_matches() -> None:
    selection = select_workflow_profile(
        task_class="unknown",
        required_capabilities=[],
        policy=policy(route="deep_agent"),
        workflows=load_default_workflow_registry(),
        capabilities=capabilities(),
    )

    assert selection.route == "deep_agent"
    assert selection.workflowProfile is None


def test_selector_falls_back_to_ask_user() -> None:
    selection = select_workflow_profile(
        task_class="unknown",
        required_capabilities=[],
        policy=policy(route="ask_user"),
        workflows=load_default_workflow_registry(),
        capabilities=capabilities(),
    )

    assert selection.route == "ask_user"
    assert selection.workflowProfile is None
