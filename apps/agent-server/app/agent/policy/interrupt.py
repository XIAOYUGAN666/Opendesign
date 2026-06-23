from __future__ import annotations

from pydantic import BaseModel

from app.agent.capabilities.models import Capability
from app.agent.policy.models import HarnessPolicy

WRITE_RISKS = {"write", "destructive", "expensive", "external_effect"}


class FinalInterruptPolicy(BaseModel):
    interrupt: bool
    allowedDecisions: list[str]
    requireReason: bool = False


def resolve_final_interrupt_policy(
    capability: Capability,
    policy: HarnessPolicy,
    environment: str,
) -> FinalInterruptPolicy:
    high_impact = bool(set(capability.risks).intersection(WRITE_RISKS))
    interrupt = policy.approvalPolicy.requiresApproval or high_impact
    require_reason = environment == "production" and "destructive" in capability.risks
    return FinalInterruptPolicy(
        interrupt=interrupt,
        allowedDecisions=["approve", "reject"] if interrupt else [],
        requireReason=require_reason,
    )
