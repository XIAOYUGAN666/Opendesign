from app.agent.capabilities.models import Capability
from app.agent.policy.interrupt import (
    FinalInterruptPolicyInput,
    ProviderInterruptConfig,
    resolve_final_interrupt_policy,
)
from app.agent.policy.models import (
    ApprovalPolicy,
    FailurePolicy,
    HarnessPolicy,
    RoutePolicy,
    ToolBudget,
)


def capability(
    *,
    action: str = "update",
    risks: list[str] | None = None,
) -> Capability:
    return Capability(
        capabilityId="software_write",
        providerId="software",
        domain="engineering_software",
        resourceType="desktop_software",
        actions=[action],
        risks=risks or ["write"],
        execution="mcp",
    )


def policy(*, requires_approval: bool = True) -> HarnessPolicy:
    return HarnessPolicy(
        allowedDomains=["engineering_software"],
        allowedActions=["read", "update"],
        allowedRisks=["read", "write", "destructive"],
        toolBudget=ToolBudget(maxToolCalls=3),
        failurePolicy=FailurePolicy(),
        approvalPolicy=ApprovalPolicy(requiresApproval=requires_approval),
        routePolicy=RoutePolicy(route="deep_agent"),
    )


def test_write_risk_requires_interrupt_when_policy_requires_approval() -> None:
    final = resolve_final_interrupt_policy(
        FinalInterruptPolicyInput(
            capability=capability(),
            policy=policy(),
            environment="development",
            action="update",
            risks=["write"],
        )
    )

    assert final.interrupt is True
    assert final.allowedDecisions == ["approve", "edit", "reject", "respond"]
    assert final.requireReason == "Policy requires approval for this tool call."


def test_provider_interrupt_config_controls_allowed_decisions_and_reason() -> None:
    final = resolve_final_interrupt_policy(
        FinalInterruptPolicyInput(
            capability=capability(action="read", risks=["read"]),
            policy=policy(requires_approval=False),
            environment="development",
            action="read",
            risks=["read"],
            providerInterrupt=ProviderInterruptConfig(
                required=True,
                allowedDecisions=["approve", "reject"],
                requireReason="Provider requires approval.",
            ),
        )
    )

    assert final.interrupt is True
    assert final.allowedDecisions == ["approve", "reject"]
    assert final.requireReason == "Provider requires approval."


def test_production_destructive_risk_requires_reason() -> None:
    final = resolve_final_interrupt_policy(
        FinalInterruptPolicyInput(
            capability=capability(risks=["destructive"]),
            policy=policy(requires_approval=False),
            environment="production",
            action="update",
            risks=["destructive"],
        )
    )

    assert final.interrupt is True
    assert final.requireReason == "Production destructive action requires a reason."


def test_read_action_without_policy_or_provider_requirement_does_not_interrupt() -> None:
    final = resolve_final_interrupt_policy(
        FinalInterruptPolicyInput(
            capability=capability(action="read", risks=["read"]),
            policy=policy(requires_approval=False),
            environment="development",
            action="read",
            risks=["read"],
        )
    )

    assert final.interrupt is False
    assert final.allowedDecisions == []
    assert final.requireReason is None
