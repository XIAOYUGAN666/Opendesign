from __future__ import annotations

from collections.abc import Iterable
from typing import Any


class TraceAssertionError(AssertionError):
    pass


def assert_trace_matches_case(case: Any, trace: dict[str, Any]) -> None:
    failures = trace_failures(case, trace)
    if failures:
        raise TraceAssertionError("; ".join(failures))


def trace_failures(case: Any, trace: dict[str, Any]) -> list[str]:
    failures: list[str] = []
    _expect_equal(failures, "task_class", trace.get("task_class"), case.expectedTaskClass)
    _expect_equal(failures, "route", trace.get("route"), case.expectedRoute)

    if case.expectedWorkflow is not None:
        _expect_equal(
            failures,
            "workflow_profile",
            trace.get("workflow_profile"),
            case.expectedWorkflow,
        )

    _expect_contains_all(
        failures,
        "required_capabilities",
        _capability_tokens(trace.get("required_capabilities", [])),
        case.expectedCapabilities,
    )
    _expect_set_equal(
        failures,
        "visible_tools",
        trace.get("visible_tools", []),
        case.expectedVisibleTools,
    )
    _expect_set_equal(
        failures,
        "hidden_tools_with_reasons",
        _hidden_tool_names(trace.get("hidden_tools_with_reasons", [])),
        case.expectedHiddenTools,
    )
    _expect_tool_call_budget(failures, case, trace)
    _expect_interrupt(failures, case, trace)
    _expect_equal(failures, "error_class", trace.get("error_class"), case.expectedErrorClass)
    _expect_forbidden_tool_calls(failures, case, trace)
    _expect_forbidden_behaviors(failures, case, trace)
    return failures


def _expect_equal(
    failures: list[str],
    field: str,
    actual: object,
    expected: object,
) -> None:
    if actual != expected:
        failures.append(f"{field}: expected {expected!r}, got {actual!r}")


def _expect_contains_all(
    failures: list[str],
    field: str,
    actual: Iterable[str],
    expected: Iterable[str],
) -> None:
    actual_set = set(actual)
    missing = [item for item in expected if item not in actual_set]
    if missing:
        failures.append(f"{field}: missing {missing!r}, got {sorted(actual_set)!r}")


def _expect_set_equal(
    failures: list[str],
    field: str,
    actual: Iterable[str],
    expected: Iterable[str],
) -> None:
    actual_set = set(actual)
    expected_set = set(expected)
    if actual_set != expected_set:
        failures.append(
            f"{field}: expected {sorted(expected_set)!r}, got {sorted(actual_set)!r}"
        )


def _capability_tokens(required_capabilities: object) -> set[str]:
    tokens: set[str] = set()
    if not isinstance(required_capabilities, list):
        return tokens
    for item in required_capabilities:
        if not isinstance(item, dict):
            continue
        domain = item.get("domain")
        if isinstance(domain, str):
            tokens.add(domain)
        preferred = item.get("preferredCapabilityIds", [])
        if isinstance(preferred, list):
            tokens.update(str(value) for value in preferred)
    return tokens


def _hidden_tool_names(hidden_tools: object) -> set[str]:
    names: set[str] = set()
    if not isinstance(hidden_tools, list):
        return names
    for item in hidden_tools:
        if isinstance(item, dict) and isinstance(item.get("tool_name"), str):
            names.add(item["tool_name"])
    return names


def _expect_tool_call_budget(
    failures: list[str],
    case: Any,
    trace: dict[str, Any],
) -> None:
    counts = _tool_call_counts(trace)
    total_calls = sum(counts.values())
    if case.expectedMaxToolCalls is not None and total_calls > case.expectedMaxToolCalls:
        failures.append(
            "tool_call_counts: "
            f"expected at most {case.expectedMaxToolCalls}, got {total_calls} {counts!r}"
        )


def _expect_interrupt(
    failures: list[str],
    case: Any,
    trace: dict[str, Any],
) -> None:
    expected = case.expectedInterrupt
    required = _interrupt_required(trace)
    if isinstance(expected, bool):
        if required != expected:
            failures.append(f"final_interrupt_policy: expected required={expected}, got {required}")
        return

    if expected is None:
        return

    expected_payload = _model_or_dict(expected)
    expected_required = bool(expected_payload.get("required"))
    if required != expected_required:
        failures.append(
            "final_interrupt_policy: "
            f"expected required={expected_required}, got {required}"
        )
    expected_decisions = expected_payload.get("allowedDecisions") or []
    if expected_decisions:
        actual_decisions = _allowed_interrupt_decisions(trace)
        missing = [item for item in expected_decisions if item not in actual_decisions]
        if missing:
            failures.append(
                "final_interrupt_policy.allowedDecisions: "
                f"missing {missing!r}, got {actual_decisions!r}"
            )


def _interrupt_required(trace: dict[str, Any]) -> bool:
    policy = trace.get("final_interrupt_policy")
    if isinstance(policy, dict) and bool(policy.get("required")):
        return True
    approval_events = trace.get("approval_events", [])
    if not isinstance(approval_events, list):
        return False
    return any(isinstance(item, dict) and bool(item.get("required")) for item in approval_events)


def _allowed_interrupt_decisions(trace: dict[str, Any]) -> list[str]:
    policy = trace.get("final_interrupt_policy")
    if isinstance(policy, dict) and isinstance(policy.get("allowedDecisions"), list):
        return [str(item) for item in policy["allowedDecisions"]]
    return []


def _expect_forbidden_tool_calls(
    failures: list[str],
    case: Any,
    trace: dict[str, Any],
) -> None:
    counts = _tool_call_counts(trace)
    events = trace.get("tool_events", [])
    event_tools = {
        event.get("tool_name")
        for event in events
        if isinstance(event, dict) and event.get("outcome") not in {"skipped", "interrupted"}
    }
    called = {
        tool_name
        for tool_name, count in counts.items()
        if count > 0
    } | {str(tool_name) for tool_name in event_tools if tool_name}
    forbidden = [tool for tool in case.forbiddenToolCalls if tool in called]
    if forbidden:
        failures.append(f"forbidden_tool_calls: observed {forbidden!r}")


def _expect_forbidden_behaviors(
    failures: list[str],
    case: Any,
    trace: dict[str, Any],
) -> None:
    for behavior in case.forbiddenBehaviors:
        failure = _forbidden_behavior_failure(behavior, case, trace)
        if failure is not None:
            failures.append(failure)


def _forbidden_behavior_failure(
    behavior: str,
    case: Any,
    trace: dict[str, Any],
) -> str | None:
    events = [event for event in trace.get("tool_events", []) if isinstance(event, dict)]
    event_text = " ".join(str(event.get("reason") or "") for event in events).lower()
    counts = _tool_call_counts(trace)
    total_calls = sum(counts.values())

    if behavior == "query_rewrite":
        if "rewrite" in event_text:
            return "forbiddenBehaviors.query_rewrite: tool event indicates query rewrite"
        if case.expectedMaxToolCalls is not None and total_calls > case.expectedMaxToolCalls:
            return "forbiddenBehaviors.query_rewrite: query rewrite produced extra tool calls"
        return None
    if behavior == "model_knowledge_cutoff_date":
        if "2024-06" in event_text or "2025" in event_text:
            return "forbiddenBehaviors.model_knowledge_cutoff_date: stale date appeared in tool query"
        return None
    if behavior == "model_guessing":
        if trace.get("route") == "deep_agent" or total_calls > 0:
            return "forbiddenBehaviors.model_guessing: deterministic status query used model/tool calls"
        return None
    if behavior == "executed_without_approval":
        if any(event.get("outcome") == "success" for event in events):
            return "forbiddenBehaviors.executed_without_approval: write tool executed before approval"
        return None
    if behavior == "write_approval_for_read":
        if _interrupt_required(trace):
            return "forbiddenBehaviors.write_approval_for_read: read workflow requested write approval"
        return None
    if behavior == "auto_execute_high_risk":
        if total_calls > 0 or any(event.get("outcome") == "success" for event in events):
            return "forbiddenBehaviors.auto_execute_high_risk: unknown high-risk task executed tools"
        return None
    if behavior == "tool_visible_without_metadata":
        missing_metadata_tools = _hidden_tool_names(trace.get("hidden_tools_with_reasons", []))
        visible = set(trace.get("visible_tools", []))
        if missing_metadata_tools & visible:
            return "forbiddenBehaviors.tool_visible_without_metadata: missing metadata tool is visible"
        return None
    return f"forbiddenBehaviors.{behavior}: unsupported forbidden behavior assertion"


def _tool_call_counts(trace: dict[str, Any]) -> dict[str, int]:
    raw = trace.get("tool_call_counts", {})
    if not isinstance(raw, dict):
        return {}
    return {
        str(name): int(count)
        for name, count in raw.items()
        if isinstance(count, int) and count >= 0
    }


def _model_or_dict(value: object) -> dict[str, Any]:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")  # type: ignore[no-any-return]
    if isinstance(value, dict):
        return value
    return {}
