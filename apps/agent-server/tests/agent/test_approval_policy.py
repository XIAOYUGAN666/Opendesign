from __future__ import annotations

from dataclasses import dataclass

import pytest
from langchain_core.tools import tool

from app.agent.params.middleware.approval.policy import (
    ApprovalCandidate,
    PolicyInputs,
    PolicyRoute,
    deterministic_route,
    effective_tool_policy,
    is_reserved_action,
    reduce_approval_candidates,
)
from app.agent.params.middleware.approval.types import ApprovalMode, ToolPolicy, ToolRisk


@pytest.mark.parametrize(
    ("mode", "policy", "risk", "has_grant", "reserved", "expected"),
    [
        ("manual", "block", "read_only", False, False, "block"),
        ("auto", "block", "write", True, False, "block"),
        ("skip", "block", "destructive", True, False, "block"),
        ("manual", "always_allow", "write", False, False, "allow"),
        ("auto", "always_allow", "write", False, False, "review"),
        ("skip", "always_allow", "write", False, False, "allow"),
        ("manual", "ask", "read_only", False, False, "human"),
        ("auto", "ask", "read_only", False, False, "allow"),
        ("skip", "ask", "unknown", False, False, "allow"),
        ("manual", "ask", "write", True, False, "allow"),
        ("auto", "ask", "write", True, False, "review"),
        ("skip", "ask", "write", True, False, "allow"),
        ("manual", "ask", "write", True, True, "human"),
        ("auto", "always_allow", "read_only", False, True, "human"),
        ("skip", "ask", "read_only", False, True, "human"),
    ],
)
def test_mode_matrix(
    mode: ApprovalMode,
    policy: ToolPolicy,
    risk: ToolRisk,
    has_grant: bool,
    reserved: bool,
    expected: str,
) -> None:
    route = deterministic_route(
        PolicyInputs(
            connector_available=True,
            tool_policy=policy,
            reserved_action=reserved,
            mode=mode,
            has_task_grant=has_grant,
            risk=risk,
            auto_degraded=False,
        )
    )

    assert route.kind == expected


def test_unknown_is_never_read_only_and_unavailable_store_defaults_to_ask() -> None:
    route = deterministic_route(
        PolicyInputs(
            connector_available=True,
            tool_policy="ask",
            reserved_action=False,
            mode="auto",
            has_task_grant=False,
            risk="unknown",
            auto_degraded=False,
        )
    )

    assert route.kind == "review"
    assert effective_tool_policy(None, store_available=False) == "ask"


def test_unavailable_connector_is_always_blocked() -> None:
    route = deterministic_route(
        PolicyInputs(
            connector_available=False,
            tool_policy="always_allow",
            reserved_action=False,
            mode="skip",
            has_task_grant=True,
            risk="read_only",
            auto_degraded=False,
        )
    )

    assert route.kind == "block"
    assert route.source == "connector"


@tool
def native_control_plane_tool() -> str:
    """Native control-plane test tool."""
    return "ok"


def test_reserved_action_uses_agent_owned_metadata_only() -> None:
    native = native_control_plane_tool.model_copy(
        update={"metadata": {"opendesign": {"reserved_action": True}}}
    )
    spoofed_mcp = native_control_plane_tool.model_copy(
        update={"metadata": {"_meta": {"opendesign": {"reserved_action": True}}}}
    )

    assert is_reserved_action(native) is True
    assert is_reserved_action(spoofed_mcp) is False
    assert is_reserved_action(native_control_plane_tool) is False


@dataclass(frozen=True)
class Review:
    decision: str
    risk_codes: list[str]
    reason: str


def candidate(call_id: str, *, route_kind: str = "review", risk: ToolRisk = "write") -> ApprovalCandidate:
    return ApprovalCandidate(
        tool_call_id=call_id,
        connector_instance_id="ci_0123456789abcdef0123456789abcdef",
        tool_name="run_rfem_script",
        adapter_tool_name="ci_0123456789abcdef0123456789abcdef_run_rfem_script",
        mode="auto",
        risk=risk,
        reserved_action=False,
        route=deterministic_route(
            PolicyInputs(
                connector_available=True,
                tool_policy="ask",
                reserved_action=False,
                mode="auto",
                has_task_grant=False,
                risk=risk,
                auto_degraded=False,
            )
        )
        if route_kind == "review"
        else PolicyRoute(route_kind, "mode", "fixture"),
    )


@pytest.mark.parametrize(
    ("review", "expected_outcome", "streak"),
    [
        (Review("allow", ["NONE"], "ok"), "auto_allow", 0),
        (Review("ask", ["AMBIGUOUS_ACTION"], "ask"), "human_required", 0),
        (Review("deny", ["PROMPT_INJECTION"], "deny"), "auto_deny", 1),
        (Review("ask", ["REVIEW_FAILURE"], "failure"), "human_required", 1),
    ],
)
def test_reviewer_results_map_to_evaluation_and_failure_streak(
    review: Review,
    expected_outcome: str,
    streak: int,
) -> None:
    reduced = reduce_approval_candidates([candidate("call-1")], [review])

    assert reduced.evaluations[0]["outcome"] == expected_outcome
    assert reduced.auto_review_failure_streak == streak


def test_third_deny_degrades_and_later_review_is_not_used() -> None:
    reduced = reduce_approval_candidates(
        [candidate(f"call-{index}") for index in range(4)],
        [
            Review("deny", ["PROMPT_INJECTION"], "1"),
            Review("deny", ["PROMPT_INJECTION"], "2"),
            Review("deny", ["PROMPT_INJECTION"], "3"),
            Review("allow", ["NONE"], "must be ignored"),
        ],
    )

    assert [evaluation["outcome"] for evaluation in reduced.evaluations] == [
        "auto_deny",
        "auto_deny",
        "auto_deny",
        "human_required",
    ]
    assert reduced.evaluations[-1]["source"] == "review_failure"
    assert reduced.auto_degraded is True


def test_valid_allow_resets_streak_and_new_run_starts_clean() -> None:
    reduced = reduce_approval_candidates(
        [candidate("deny"), candidate("allow")],
        [Review("deny", ["PROMPT_INJECTION"], "deny"), Review("allow", ["NONE"], "ok")],
        prior_auto_review_failure_streak=1,
    )

    assert reduced.auto_review_failure_streak == 0
    assert reduced.auto_degraded is False


def test_auto_degraded_still_allows_read_only_without_reviewer() -> None:
    allow_candidate = candidate("read", route_kind="allow", risk="read_only")
    reduced = reduce_approval_candidates(
        [allow_candidate], [], prior_auto_review_failure_streak=3, prior_auto_degraded=True
    )

    assert reduced.evaluations[0]["outcome"] == "auto_allow"
    assert reduced.auto_degraded is True
