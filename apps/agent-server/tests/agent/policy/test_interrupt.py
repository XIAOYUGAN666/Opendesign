from app.agent.capabilities.models import Capability
from app.agent.policy.interrupt import resolve_final_interrupt_policy
from app.agent.policy.models import (
    ApprovalPolicy,
    FailurePolicy,
    HarnessPolicy,
    RoutePolicy,
    ToolBudget,
)


def test_write_risk_requires_interrupt_when_policy_requires_approval() -> None:
    capability = Capability(
        capabilityId="software_write",
        providerId="software",
        domain="engineering_software",
        resourceType="desktop_software",
        actions=["update"],
        risks=["write"],
        execution="mcp",
    )
    policy = HarnessPolicy(
        allowedDomains=["engineering_software"],
        allowedActions=["update"],
        allowedRisks=["write"],
        toolBudget=ToolBudget(maxToolCalls=3),
        failurePolicy=FailurePolicy(),
        approvalPolicy=ApprovalPolicy(requiresApproval=True),
        routePolicy=RoutePolicy(route="deep_agent"),
    )

    final = resolve_final_interrupt_policy(capability, policy, "development")

    assert final.interrupt is True
    assert final.allowedDecisions == ["approve", "reject"]
