from app.agent.capabilities.models import Capability, CapabilityRegistry
from app.agent.policy.models import (
    ApprovalPolicy,
    FailurePolicy,
    HarnessPolicy,
    RoutePolicy,
    ToolBudget,
)
from app.agent.tools.runtime_state import ProviderRuntime, ToolRuntime, ToolRuntimeState
from app.agent.workflows.provider_status import provider_status_workflow


def policy() -> HarnessPolicy:
    return HarnessPolicy(
        allowedDomains=["web", "engineering_software"],
        allowedActions=["read"],
        allowedRisks=["read"],
        toolBudget=ToolBudget(maxToolCalls=2),
        failurePolicy=FailurePolicy(),
        approvalPolicy=ApprovalPolicy(requiresApproval=False),
        routePolicy=RoutePolicy(route="deterministic", workflow="provider_status"),
    )


def capabilities() -> CapabilityRegistry:
    return CapabilityRegistry(
        capabilities=[
            Capability(
                capabilityId="web_search",
                providerId="native",
                domain="web",
                resourceType="external_web",
                actions=["read"],
                risks=["read"],
                execution="server",
            ),
            Capability(
                capabilityId="rfem_software",
                providerId="rfem",
                domain="engineering_software",
                resourceType="desktop_software",
                actions=["read", "execute"],
                risks=["read", "external_effect"],
                execution="mcp",
            ),
        ]
    )


def runtime() -> ToolRuntimeState:
    return ToolRuntimeState(
        revision=5,
        providers=[
            ProviderRuntime(providerId="native", status="running"),
            ProviderRuntime(providerId="rfem", status="stopped"),
            ProviderRuntime(providerId="broken", status="error"),
        ],
        tools=[
            ToolRuntime(
                toolName="web_search",
                capabilityId="web_search",
                providerId="native",
                action="read",
                risks=["read"],
                enabled=True,
                execution="server",
            ),
            ToolRuntime(
                toolName="web_search_disabled",
                capabilityId="web_search",
                providerId="native",
                action="read",
                risks=["read"],
                enabled=False,
                execution="server",
            ),
            ToolRuntime(
                toolName="rfem_read",
                capabilityId="rfem_software",
                providerId="rfem",
                action="read",
                risks=["read"],
                enabled=True,
                execution="mcp",
            ),
            ToolRuntime(
                toolName="rfem_execute",
                capabilityId="rfem_software",
                providerId="native",
                action="execute",
                risks=["external_effect"],
                enabled=True,
                execution="mcp",
            ),
            ToolRuntime(
                toolName="broken_tool",
                capabilityId="web_search",
                providerId="broken",
                action="read",
                risks=["read"],
                enabled=True,
                execution="server",
            ),
        ],
    )


async def test_provider_status_reports_runtime_and_policy_states() -> None:
    result = await provider_status_workflow(
        {
            "capabilityRegistry": capabilities(),
            "toolRuntimeState": runtime(),
            "policy": policy(),
        }
    )

    statuses = {item["toolName"]: item["status"] for item in result["providerStatus"]}
    assert statuses["web_search"] == "available"
    assert statuses["web_search_disabled"] == "disabled"
    assert statuses["rfem_read"] == "provider_stopped"
    assert statuses["rfem_execute"] == "policy_blocked"
    assert statuses["broken_tool"] == "provider_error"
    assert result["providerRuntimeRevision"] == 5
    assert "web_search" in result["finalResponse"]
