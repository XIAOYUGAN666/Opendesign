from app.agent.capabilities.models import Capability, CapabilityRegistry
from app.agent.policy.models import (
    ApprovalPolicy,
    FailurePolicy,
    HarnessPolicy,
    RoutePolicy,
    ToolBudget,
)
from app.agent.tools.runtime_state import ProviderRuntime, ToolRuntime, ToolRuntimeState
from app.agent.tools.visibility import resolve_visible_tool_names


def test_visibility_requires_capability_runtime_and_policy() -> None:
    capabilities = CapabilityRegistry(
        capabilities=[
            Capability(
                capabilityId="web_search",
                providerId="native",
                domain="web",
                resourceType="external_web",
                actions=["search"],
                risks=["external_effect"],
                execution="server",
            )
        ]
    )
    runtime = ToolRuntimeState(
        providers=[ProviderRuntime(providerId="native", status="running")],
        tools=[
            ToolRuntime(
                toolName="web_search",
                capabilityId="web_search",
                providerId="native",
                action="search",
                risks=["external_effect"],
                enabled=True,
                execution="server",
            )
        ],
    )
    policy = HarnessPolicy(
        allowedDomains=["web"],
        allowedActions=["search"],
        allowedRisks=["external_effect"],
        toolBudget=ToolBudget(maxToolCalls=1),
        failurePolicy=FailurePolicy(),
        approvalPolicy=ApprovalPolicy(requiresApproval=False),
        routePolicy=RoutePolicy(route="deterministic", workflow="current_lookup"),
    )

    assert resolve_visible_tool_names(capabilities, runtime, policy) == ["web_search"]
