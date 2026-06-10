from __future__ import annotations

import ast
from collections.abc import Mapping, Sequence
from typing import Any

from app.agent.harness.state import LayeredAgentState

MAX_UI_EVENTS = 100
MAX_MIDDLEWARE_PLAN_PREVIEW_CHARS = 2048
STATE_VERSION = "2026-06-10.v1"


def project_layered_state(
    legacy_state: Mapping[str, Any],
    *,
    events: Sequence[Mapping[str, Any]],
    kernel_mode: str = "shadow",
) -> LayeredAgentState:
    event_list = [_copy_mapping(event) for event in events]
    sorted_events = sorted(event_list, key=_event_sequence)
    recent_events = sorted_events[-MAX_UI_EVENTS:]
    messages = _copy_list(legacy_state.get("messages"))

    harness: dict[str, Any] = {
        "kernel_mode": kernel_mode,
        "state_version": STATE_VERSION,
        "event_cursor": _event_cursor(recent_events),
    }
    middleware_names = _extract_middleware_names_from_events(sorted_events)
    if middleware_names:
        harness["middleware_plan"] = {"middleware_names": middleware_names}

    return {
        "conversation": {
            "message_count": len(messages),
            "latest_message_type": _latest_message_type(messages),
        },
        "runtime": _runtime_namespace(legacy_state),
        "harness": harness,
        "model": _model_namespace(legacy_state),
        "tools": _tools_namespace(legacy_state),
        "extensions": _extensions_namespace(legacy_state),
        "planning": _planning_namespace(legacy_state),
        "memory": {},
        "context": _context_namespace(legacy_state),
        "knowledge": _knowledge_namespace(legacy_state),
        "tasks": _tasks_namespace(legacy_state),
        "ui": {
            "run_inspector": {
                "events": recent_events,
                "event_count": len(event_list),
                "latest_status": _latest_status(sorted_events),
                "middleware_plan": middleware_names,
            }
        },
    }


def _event_sequence(event: Mapping[str, Any]) -> int:
    try:
        return int(event.get("sequence", 0))
    except (TypeError, ValueError):
        return 0


def _event_cursor(sorted_events: Sequence[Mapping[str, Any]]) -> int:
    if not sorted_events:
        return 0
    return _event_sequence(sorted_events[-1])


def _latest_status(sorted_events: list[dict[str, Any]]) -> str:
    if not sorted_events:
        return "idle"
    event_type = sorted_events[-1].get("event_type")
    if event_type == "run.failed":
        return "failed"
    if event_type == "run.finished":
        return "finished"
    return "running"


def _latest_message_type(messages: list[Any]) -> str | None:
    if not messages:
        return None
    message = messages[-1]
    if isinstance(message, Mapping):
        for key in ("type", "role", "message_type"):
            value = message.get(key)
            if isinstance(value, str):
                return value
    for attribute in ("type", "role", "message_type"):
        value = getattr(message, attribute, None)
        if isinstance(value, str):
            return value
    return type(message).__name__


def _copy_mapping(value: Mapping[Any, Any]) -> dict[Any, Any]:
    return {key: _copy_value(item) for key, item in value.items()}


def _copy_value(value: Any, *, _tuple_as_list: bool = True) -> Any:
    if isinstance(value, Mapping):
        return _copy_mapping(value)
    if isinstance(value, list):
        return [_copy_value(item) for item in value]
    if isinstance(value, tuple):
        copied_items = (_copy_value(item, _tuple_as_list=_tuple_as_list) for item in value)
        if _tuple_as_list:
            return list(copied_items)
        return tuple(copied_items)
    if isinstance(value, set):
        return {_copy_value(item, _tuple_as_list=False) for item in value}
    if isinstance(value, frozenset):
        return frozenset(_copy_value(item, _tuple_as_list=False) for item in value)
    return value


def _copy_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return [_copy_value(item) for item in value]
    if isinstance(value, tuple):
        return [_copy_value(item) for item in value]
    return []


def _put_if_present(
    namespace: dict[str, Any],
    legacy_state: Mapping[str, Any],
    legacy_key: str,
    projected_key: str,
) -> None:
    if legacy_key in legacy_state:
        namespace[projected_key] = _copy_value(legacy_state[legacy_key])


def _runtime_namespace(legacy_state: Mapping[str, Any]) -> dict[str, Any]:
    runtime: dict[str, Any] = {}
    for key in (
        "execution_cwd",
        "team_thread_id",
        "team_agent_name",
        "team_current_task_id",
    ):
        _put_if_present(runtime, legacy_state, key, key)
    return runtime


def _model_namespace(legacy_state: Mapping[str, Any]) -> dict[str, Any]:
    model: dict[str, Any] = {}
    _put_if_present(model, legacy_state, "selected_model", "selected")
    _put_if_present(model, legacy_state, "model_selection", "selection")
    _put_if_present(model, legacy_state, "model_trace", "trace")
    return model


def _tools_namespace(legacy_state: Mapping[str, Any]) -> dict[str, Any]:
    tools: dict[str, Any] = {}
    _put_if_present(tools, legacy_state, "pending_tool_approval", "pending_approval")
    return tools


def _extensions_namespace(legacy_state: Mapping[str, Any]) -> dict[str, Any]:
    raw_extensions = legacy_state.get("mcp")
    if isinstance(raw_extensions, Mapping):
        return _copy_mapping(raw_extensions)
    return {}


def _planning_namespace(legacy_state: Mapping[str, Any]) -> dict[str, Any]:
    planning: dict[str, Any] = {}
    _put_if_present(planning, legacy_state, "agent_todos", "todos")
    _put_if_present(planning, legacy_state, "agent_tasks", "agent_tasks")
    _put_if_present(
        planning,
        legacy_state,
        "todo_rounds_since_update",
        "todo_rounds_since_update",
    )
    return planning


def _context_namespace(legacy_state: Mapping[str, Any]) -> dict[str, Any]:
    context: dict[str, Any] = {}
    _put_if_present(context, legacy_state, "context_summary", "summary")
    return context


def _knowledge_namespace(legacy_state: Mapping[str, Any]) -> dict[str, Any]:
    knowledge: dict[str, Any] = {}
    key_map = {
        "knowledge_selected_source_ids": "selected_source_ids",
        "knowledge_query": "query",
        "knowledge_attempts": "attempts",
        "knowledge_results": "results",
        "knowledge_status": "status",
        "knowledge_error": "error",
        "last_knowledge_results": "last_results",
    }
    for legacy_key, projected_key in key_map.items():
        _put_if_present(knowledge, legacy_state, legacy_key, projected_key)
    return knowledge


def _tasks_namespace(legacy_state: Mapping[str, Any]) -> dict[str, Any]:
    tasks: dict[str, Any] = {}
    _put_if_present(tasks, legacy_state, "agent_tasks", "agent_tasks")
    _put_if_present(tasks, legacy_state, "background_tasks", "background_tasks")
    _put_if_present(
        tasks,
        legacy_state,
        "background_notifications",
        "background_notifications",
    )
    _put_if_present(tasks, legacy_state, "team_members", "team_members")
    _put_if_present(tasks, legacy_state, "team_messages", "team_messages")
    _put_if_present(tasks, legacy_state, "team_protocols", "team_protocols")
    return tasks


def _extract_middleware_names_from_events(
    sorted_events: list[dict[str, Any]],
) -> list[str]:
    for event in reversed(sorted_events):
        if event.get("event_type") != "middleware.plan.created":
            continue
        output_summary = event.get("output_summary")
        return _extract_middleware_names(output_summary)
    return []


def _extract_middleware_names(output_summary: Any) -> list[str]:
    if not isinstance(output_summary, Mapping):
        return []

    direct_names = _names_from_value(output_summary.get("middleware_names"))
    if direct_names:
        return direct_names

    preview = output_summary.get("preview")
    if isinstance(preview, str):
        parsed_preview = _parse_summary_preview(output_summary)
        if isinstance(parsed_preview, Mapping):
            return _names_from_value(parsed_preview.get("middleware_names"))
    return []


def _names_from_value(value: Any) -> list[str]:
    if isinstance(value, Mapping):
        if isinstance(value.get("preview"), str):
            parsed_preview = _parse_summary_preview(value)
            return _names_from_value(parsed_preview)
        return []

    if isinstance(value, str):
        return [value]

    if isinstance(value, Sequence):
        return [name for item in value if (name := _name_from_item(item)) is not None]

    return []


def _name_from_item(item: Any) -> str | None:
    if isinstance(item, str):
        return item
    if isinstance(item, Mapping):
        name = item.get("name")
        if isinstance(name, str):
            return name
    return None


def _parse_summary_preview(output_summary: Mapping[str, Any]) -> Any:
    preview = output_summary.get("preview")
    if not isinstance(preview, str):
        return None
    if output_summary.get("truncated") is not False:
        return None
    if len(preview) > MAX_MIDDLEWARE_PLAN_PREVIEW_CHARS:
        return None
    try:
        return ast.literal_eval(preview)
    except (SyntaxError, ValueError, TypeError, RecursionError):
        return None
