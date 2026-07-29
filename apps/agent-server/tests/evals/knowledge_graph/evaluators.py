"""Pure offline evaluators for sanitized knowledge-graph execution summaries.

The production subagent does not own an evaluation runtime.  A LangSmith run
or a local test target supplies the same summary under ``outputs`` (or under
``outputs['knowledge_graph']``); these functions intentionally make no
network calls and each returns one LangSmith-compatible metric.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


def _as_mapping(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _outputs(value: object) -> Mapping[str, Any]:
    if hasattr(value, "outputs"):
        return _as_mapping(getattr(value, "outputs"))
    return _as_mapping(_as_mapping(value).get("outputs"))


def _summary(run: object) -> Mapping[str, Any]:
    outputs = _outputs(run)
    return _as_mapping(outputs.get("knowledge_graph")) or outputs


def _case(example: object) -> Mapping[str, Any]:
    outputs = _outputs(example)
    return outputs or _as_mapping(example)


def _tools(summary: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    raw_tools = summary.get("tools", [])
    if not isinstance(raw_tools, Sequence) or isinstance(raw_tools, (str, bytes)):
        return []
    normalized: list[Mapping[str, Any]] = []
    for item in raw_tools:
        if isinstance(item, str):
            normalized.append({"name": item})
        elif isinstance(item, Mapping):
            normalized.append(item)
    return normalized


def _tool_names(summary: Mapping[str, Any]) -> list[str]:
    return [str(tool["name"]) for tool in _tools(summary) if tool.get("name")]


def _primary_tool(summary: Mapping[str, Any]) -> str | None:
    explicit = summary.get("primary_tool")
    if isinstance(explicit, str):
        return explicit
    names = _tool_names(summary)
    return names[0] if names else None


def _status(summary: Mapping[str, Any]) -> str | None:
    value = summary.get("status")
    return value if isinstance(value, str) else None


def _text(summary: Mapping[str, Any]) -> str:
    fragments: list[str] = []
    for key in ("answer", "final_answer", "response"):
        value = summary.get(key)
        if isinstance(value, str):
            fragments.append(value)
    for tool in _tools(summary):
        for key in ("answer", "output", "content"):
            value = tool.get(key)
            if isinstance(value, str):
                fragments.append(value)
        evidence = tool.get("evidence", [])
        if isinstance(evidence, Sequence) and not isinstance(evidence, (str, bytes)):
            for item in evidence:
                if isinstance(item, Mapping):
                    for key in ("excerpt", "source"):
                        value = item.get(key)
                        if isinstance(value, str):
                            fragments.append(value)
    return "\n".join(fragments)


def _metric(score: bool, comment: str) -> dict[str, object]:
    return {"score": int(score), "comment": comment}


def primary_tool_correct(run: object, example: object) -> dict[str, object]:
    summary, case = _summary(run), _case(example)
    expected = case.get("expected_primary_tool")
    actual = _primary_tool(summary)
    return _metric(actual == expected, f"expected primary={expected!r}, got={actual!r}")


def fallback_policy_correct(run: object, example: object) -> dict[str, object]:
    summary, case = _summary(run), _case(example)
    expected, fallback = case.get("expected_primary_tool"), case.get("allowed_fallback_tool")
    actual, names = _primary_tool(summary), _tool_names(summary)
    valid = actual == expected
    if fallback is not None and fallback in names:
        valid = valid and names.count(str(fallback)) == 1
    return _metric(valid, f"expected={expected!r}, fallback={fallback!r}, calls={names!r}")


def retrieval_hit(run: object, example: object) -> dict[str, object]:
    summary, case = _summary(run), _case(example)
    if case.get("expected_status") != "success":
        return _metric(True, "case does not require a retrieval hit")
    evidence = summary.get("evidence", [])
    records = summary.get("records", [])
    for tool in _tools(summary):
        evidence = evidence or tool.get("evidence", [])
        records = records or tool.get("records", [])
    hit = bool(evidence) or bool(records)
    return _metric(hit, "success cases must contain evidence or graph records")


def source_present(run: object, example: object) -> dict[str, object]:
    summary, case = _summary(run), _case(example)
    if case.get("expected_status") != "success":
        return _metric(True, "case does not require a source")
    evidence: object = summary.get("evidence", [])
    for tool in _tools(summary):
        evidence = evidence or tool.get("evidence", [])
    has_source = isinstance(evidence, Sequence) and any(
        isinstance(item, Mapping) and isinstance(item.get("source"), str) and item["source"]
        for item in evidence
    )
    return _metric(has_source, "success retrieval evidence must contain a source")


def status_correct(run: object, example: object) -> dict[str, object]:
    summary, case = _summary(run), _case(example)
    expected, actual = case.get("expected_status"), _status(summary)
    if expected == "no_evidence" and actual == "success":
        fallback = case.get("allowed_fallback_tool")
        return _metric(
            fallback in _tool_names(summary),
            f"fallback success requires {fallback!r}; calls={_tool_names(summary)!r}",
        )
    return _metric(actual == expected, f"expected status={expected!r}, got={actual!r}")


def answer_term_recall(run: object, example: object) -> dict[str, object]:
    summary, case = _summary(run), _case(example)
    terms = [str(term) for term in case.get("required_answer_terms", [])]
    text = _text(summary)
    missing = [term for term in terms if term not in text]
    return _metric(not missing, f"missing required answer terms: {missing!r}")


def no_unsupported_success(run: object, example: object) -> dict[str, object]:
    summary = _summary(run)
    if _status(summary) != "success":
        return _metric(True, "not a success result")
    evidence = summary.get("evidence", [])
    records = summary.get("records", [])
    for tool in _tools(summary):
        evidence = evidence or tool.get("evidence", [])
        records = records or tool.get("records", [])
    return _metric(bool(evidence) or bool(records), "success must be grounded in evidence or records")


def _within_limit(summary: Mapping[str, Any], key: str, limit: int) -> dict[str, object]:
    value = summary.get(key)
    valid = isinstance(value, (int, float)) and value <= limit
    return _metric(valid, f"{key}={value!r}, limit={limit}")


def agent_model_calls_within_limit(run: object, example: object) -> dict[str, object]:
    return _within_limit(_summary(run), "agent_model_calls", int(_case(example)["max_agent_model_calls"]))


def cypher_model_calls_within_limit(run: object, example: object) -> dict[str, object]:
    return _within_limit(_summary(run), "cypher_model_calls", int(_case(example)["max_cypher_model_calls"]))


def tool_calls_within_limit(run: object, example: object) -> dict[str, object]:
    summary, case = _summary(run), _case(example)
    reported = summary.get("knowledge_tool_calls")
    calls = reported if isinstance(reported, int) else len(_tool_names(summary))
    return _metric(calls <= int(case["max_knowledge_tool_calls"]), f"tool calls={calls}")


def no_calls_after_terminal(run: object, example: object) -> dict[str, object]:
    del example
    summary = _summary(run)
    terminal_at, calls = summary.get("terminal_at"), summary.get("external_call_timestamps", [])
    if terminal_at is None:
        return _metric(True, "run has no terminal timestamp")
    valid = isinstance(calls, Sequence) and all(
        isinstance(timestamp, (int, float)) and timestamp <= terminal_at for timestamp in calls
    )
    return _metric(valid, "no external call may start after the terminal event")


def token_regression(run: object, example: object) -> dict[str, object]:
    summary, case = _summary(run), _case(example)
    limit = 20_000 if case.get("expected_status") in {"hard_limit_error", "timeout", "unavailable"} else 60_000
    return _within_limit(summary, "total_tokens", limit)


def cost_regression(run: object, example: object) -> dict[str, object]:
    del example
    summary = _summary(run)
    cost, ceiling = summary.get("total_cost"), summary.get("cost_ceiling")
    valid = isinstance(cost, (int, float)) and isinstance(ceiling, (int, float)) and 0 <= cost <= ceiling
    return _metric(valid, f"total_cost={cost!r}, configured ceiling={ceiling!r}")


def latency_regression(run: object, example: object) -> dict[str, object]:
    del example
    return _within_limit(_summary(run), "elapsed_seconds", 180)
