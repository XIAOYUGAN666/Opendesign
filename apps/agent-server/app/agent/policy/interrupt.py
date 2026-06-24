from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.agent.capabilities.models import Capability
from app.agent.policy.models import HarnessPolicy

WRITE_RISKS = {"write", "destructive", "expensive", "external_effect"}
WRITE_ACTIONS = {"create", "update", "write", "execute", "export", "delete"}
Decision = Literal["approve", "edit", "reject", "respond"]
DEFAULT_DECISIONS: list[Decision] = ["approve", "edit", "reject", "respond"]


class ProviderInterruptConfig(BaseModel):
    required: bool | None = None
    allowedDecisions: list[Decision] | None = None
    requireReason: str | None = None


class FinalInterruptPolicyInput(BaseModel):
    capability: Capability
    policy: HarnessPolicy
    environment: str
    action: str
    risks: list[str]
    providerInterrupt: ProviderInterruptConfig | None = None
    providerProfile: dict[str, object] = Field(default_factory=dict)
    resourceProfile: dict[str, object] = Field(default_factory=dict)
    runtimeRevision: int = 0


class FinalInterruptPolicy(BaseModel):
    interrupt: bool
    allowedDecisions: list[Decision]
    requireReason: str | None = None


def resolve_final_interrupt_policy(input: FinalInterruptPolicyInput) -> FinalInterruptPolicy:
    provider_interrupt = input.providerInterrupt
    risks = set(input.risks or input.capability.risks)
    action = input.action
    high_impact = bool(risks.intersection(WRITE_RISKS)) or action in WRITE_ACTIONS
    profile_requires_approval = bool(
        input.providerProfile.get("requiresApproval")
        or input.resourceProfile.get("requiresApproval")
    )
    provider_requires_approval = bool(
        provider_interrupt.required if provider_interrupt is not None else False
    )
    interrupt = (
        input.policy.approvalPolicy.requiresApproval
        or high_impact
        or profile_requires_approval
        or provider_requires_approval
    )
    if not interrupt:
        return FinalInterruptPolicy(interrupt=False, allowedDecisions=[])

    allowed_decisions = (
        provider_interrupt.allowedDecisions
        if provider_interrupt is not None and provider_interrupt.allowedDecisions
        else DEFAULT_DECISIONS
    )
    return FinalInterruptPolicy(
        interrupt=True,
        allowedDecisions=allowed_decisions,
        requireReason=_require_reason(input, high_impact),
    )


def _require_reason(input: FinalInterruptPolicyInput, high_impact: bool) -> str:
    provider_interrupt = input.providerInterrupt
    if provider_interrupt is not None and provider_interrupt.requireReason:
        return provider_interrupt.requireReason
    if input.environment == "production" and "destructive" in set(input.risks):
        return "Production destructive action requires a reason."
    if input.policy.approvalPolicy.requiresApproval:
        return "Policy requires approval for this tool call."
    if high_impact:
        return "High-impact tool call requires approval."
    return "Provider or resource profile requires approval."
