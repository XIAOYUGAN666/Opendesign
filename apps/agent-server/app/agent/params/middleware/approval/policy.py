from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from app.agent.params.context_schema.types import ApprovalMode
from app.agent.params.middleware.approval.types import (
    ApprovalEvaluation,
    ApprovalOutcome,
    ApprovalSource,
    RiskCode,
    ToolPolicy,
    ToolRisk,
)


@dataclass(frozen=True)
class PolicyInputs:
    connector_available: bool
    tool_policy: ToolPolicy
    reserved_action: bool
    mode: ApprovalMode
    has_task_grant: bool
    risk: ToolRisk
    auto_degraded: bool


@dataclass(frozen=True)
class PolicyRoute:
    kind: Literal["allow", "block", "human", "review"]
    source: ApprovalSource
    reason: str


@dataclass(frozen=True)
class ApprovalCandidate:
    tool_call_id: str
    connector_instance_id: str
    tool_name: str
    adapter_tool_name: str
    mode: ApprovalMode
    risk: ToolRisk
    reserved_action: bool
    route: PolicyRoute


@dataclass(frozen=True)
class ApprovalReduction:
    evaluations: list[ApprovalEvaluation]
    auto_review_failure_streak: int
    auto_degraded: bool


def effective_tool_policy(
    stored_policy: ToolPolicy | None,
    *,
    store_available: bool,
) -> ToolPolicy:
    """Store failures fail closed to the ordinary Ask policy."""
    if not store_available or stored_policy not in {"always_allow", "ask", "block"}:
        return "ask"
    return stored_policy


def is_reserved_action(tool: object) -> bool:
    """Trust only Agent-owned metadata, never provider-declared metadata."""
    metadata = getattr(tool, "metadata", None)
    if not isinstance(metadata, dict):
        return False
    opendesign = metadata.get("opendesign")
    return isinstance(opendesign, dict) and opendesign.get("reserved_action") is True


def deterministic_route(inputs: PolicyInputs) -> PolicyRoute:
    if not inputs.connector_available:
        return PolicyRoute("block", "connector", "Connector is unavailable.")
    if inputs.tool_policy == "block":
        return PolicyRoute("block", "tool_policy", "This tool is blocked.")
    if inputs.reserved_action:
        return PolicyRoute(
            "human",
            "reserved_action",
            "This control-plane action requires approval.",
        )
    if inputs.mode == "skip":
        return PolicyRoute("allow", "mode", "Skip allowed this call.")
    if inputs.mode == "manual":
        if inputs.tool_policy == "always_allow" or inputs.has_task_grant:
            return PolicyRoute(
                "allow",
                "task_grant" if inputs.has_task_grant else "tool_policy",
                "Existing permission allowed this call.",
            )
        return PolicyRoute("human", "mode", "Manual mode requires approval.")
    if inputs.risk == "read_only":
        return PolicyRoute("allow", "mode", "Auto allowed a read-only call.")
    if inputs.auto_degraded:
        return PolicyRoute(
            "human",
            "review_failure",
            "Automatic review is degraded for this run.",
        )
    return PolicyRoute("review", "reviewer", "Automatic review is required.")


def _review_field(review: object, field: str) -> Any:
    if isinstance(review, Mapping):
        return review.get(field)
    return getattr(review, field, None)


def _review_failure() -> tuple[None, list[RiskCode], str]:
    return None, ["REVIEW_FAILURE"], "Automatic review unavailable; approval is required."


def _validated_reviewer_result(
    review: object | None,
) -> tuple[Literal["allow", "ask", "deny"] | None, list[RiskCode], str]:
    if review is None:
        return _review_failure()
    decision = _review_field(review, "decision")
    risk_codes = _review_field(review, "risk_codes")
    reason = _review_field(review, "reason")
    if decision not in {"allow", "ask", "deny"}:
        return _review_failure()
    if not isinstance(risk_codes, list) or not all(isinstance(code, str) for code in risk_codes):
        return _review_failure()
    if not isinstance(reason, str) or not reason:
        return _review_failure()
    return decision, list(risk_codes), reason


def _evaluation(
    candidate: ApprovalCandidate,
    *,
    outcome: ApprovalOutcome,
    source: ApprovalSource,
    risk_codes: list[RiskCode],
    reason: str,
) -> ApprovalEvaluation:
    return {
        "tool_call_id": candidate.tool_call_id,
        "connector_instance_id": candidate.connector_instance_id,
        "tool_name": candidate.tool_name,
        "adapter_tool_name": candidate.adapter_tool_name,
        "mode": candidate.mode,
        "outcome": outcome,
        "source": source,
        "risk": candidate.risk,
        "risk_codes": risk_codes,
        "reason": reason,
        "reserved_action": candidate.reserved_action,
    }


def reduce_approval_candidates(
    candidates: Sequence[ApprovalCandidate],
    reviewer_results: Sequence[object],
    *,
    prior_auto_review_failure_streak: int = 0,
    prior_auto_degraded: bool = False,
) -> ApprovalReduction:
    """Reduce reviewer outputs in tool-call order, independent of completion order."""
    evaluations: list[ApprovalEvaluation] = []
    review_index = 0
    streak = prior_auto_review_failure_streak
    degraded = prior_auto_degraded or streak >= 3

    for candidate in candidates:
        route = candidate.route
        if route.kind == "allow":
            evaluations.append(
                _evaluation(
                    candidate,
                    outcome="auto_allow",
                    source=route.source,
                    risk_codes=["NONE"],
                    reason=route.reason,
                )
            )
            continue
        if route.kind == "block":
            evaluations.append(
                _evaluation(
                    candidate,
                    outcome="blocked",
                    source=route.source,
                    risk_codes=["NONE"],
                    reason=route.reason,
                )
            )
            continue
        if route.kind == "human":
            evaluations.append(
                _evaluation(
                    candidate,
                    outcome="human_required",
                    source=route.source,
                    risk_codes=["NONE"],
                    reason=route.reason,
                )
            )
            continue

        review = reviewer_results[review_index] if review_index < len(reviewer_results) else None
        review_index += 1
        if degraded:
            evaluations.append(
                _evaluation(
                    candidate,
                    outcome="human_required",
                    source="review_failure",
                    risk_codes=["REVIEW_FAILURE"],
                    reason="Automatic review is degraded for this run.",
                )
            )
            continue

        decision, risk_codes, reason = _validated_reviewer_result(review)
        if "REVIEW_FAILURE" in risk_codes:
            decision = None
        if decision == "allow":
            streak = 0
            evaluations.append(
                _evaluation(
                    candidate,
                    outcome="auto_allow",
                    source="reviewer",
                    risk_codes=risk_codes,
                    reason=reason,
                )
            )
            continue
        if decision == "ask":
            evaluations.append(
                _evaluation(
                    candidate,
                    outcome="human_required",
                    source="reviewer",
                    risk_codes=risk_codes,
                    reason=reason,
                )
            )
            continue
        if decision == "deny":
            streak += 1
            degraded = streak >= 3
            evaluations.append(
                _evaluation(
                    candidate,
                    outcome="auto_deny",
                    source="reviewer",
                    risk_codes=risk_codes,
                    reason=reason,
                )
            )
            continue

        streak += 1
        degraded = streak >= 3
        evaluations.append(
            _evaluation(
                candidate,
                outcome="human_required",
                source="review_failure",
                risk_codes=risk_codes,
                reason=reason,
            )
        )

    return ApprovalReduction(
        evaluations=evaluations,
        auto_review_failure_streak=streak,
        auto_degraded=degraded,
    )
