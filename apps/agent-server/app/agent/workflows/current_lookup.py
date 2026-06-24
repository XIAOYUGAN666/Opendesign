from __future__ import annotations

from typing import Any

from app.agent.models import AgentRuntimeContext
from app.agent.capabilities.models import CapabilityRegistry
from app.agent.tools.executor import ToolExecutionRejected
from app.agent.tools.runtime_state import ToolRuntime, ToolRuntimeState
from app.agent.workflows.current_lookup_query import (
    build_current_lookup_query,
    last_user_text,
)


async def current_lookup_workflow(state: dict) -> dict:
    visible_tools = list(state.get("visibleToolNames", []))
    if not visible_tools:
        error_class = _current_lookup_unavailable_error(state)
        return {
            "finalResponse": f"请求未执行：{error_class}",
            "errorClass": error_class,
            "toolCallCounts": {},
            "queryRewriteCount": 0,
        }

    tool_name = _select_current_lookup_tool(state, visible_tools)
    runtime_context = _runtime_context(state.get("runtimeContext"))
    query = build_current_lookup_query(
        last_user_text(state.get("messages", [])),
        runtime_context,
    )
    executor = state.get("executor")
    if executor is None:
        return {
            "finalResponse": "请求未执行：missing_executor",
            "errorClass": "missing_executor",
            "toolCallCounts": {},
            "queryRewriteCount": 0,
        }

    try:
        result = await executor.execute(tool_name, {"query": query})
    except Exception as exc:
        error_class = _classify_error(exc)
        return {
            "finalResponse": f"请求未执行：{error_class}",
            "errorClass": error_class,
            "toolCallCounts": {tool_name: 1},
            "queryRewriteCount": 0,
            "toolEvents": [
                {
                    "tool_name": tool_name,
                    **_tool_event_metadata(state, tool_name),
                    "outcome": "error",
                    "error_class": error_class,
                    "reason": f"{exc}; query={query}",
                }
            ],
        }

    return {
        "finalResponse": _stringify_result(result),
        "errorClass": None,
        "toolCallCounts": {tool_name: 1},
        "queryRewriteCount": 0,
        "toolEvents": [
            {
                "tool_name": tool_name,
                **_tool_event_metadata(state, tool_name),
                "outcome": "success",
                "error_class": None,
                "reason": f"current lookup executed once; query={query}",
            }
        ],
    }


def _runtime_context(raw: object) -> AgentRuntimeContext:
    if isinstance(raw, AgentRuntimeContext):
        return raw
    if isinstance(raw, dict):
        return AgentRuntimeContext.model_validate(raw)
    return AgentRuntimeContext()


def _classify_error(exc: Exception) -> str:
    if isinstance(exc, ToolExecutionRejected):
        return exc.error_class
    text = str(exc).lower()
    if isinstance(exc, OSError) or "ssl" in text or "connection" in text:
        return "network_error"
    return "unexpected_error"


def _stringify_result(result: Any) -> str:
    if isinstance(result, dict) and "answer" in result:
        return str(result["answer"])
    return str(result)


def _select_current_lookup_tool(state: dict, visible_tools: list[str]) -> str:
    registry = state.get("capabilityRegistry")
    runtime = state.get("toolRuntimeState")
    if isinstance(registry, CapabilityRegistry) and isinstance(runtime, ToolRuntimeState):
        for tool_name in visible_tools:
            runtime_tool = _runtime_tool(runtime, tool_name)
            if runtime_tool is None:
                continue
            try:
                capability = registry.by_id(runtime_tool.capabilityId)
            except KeyError:
                continue
            if capability.domain == "web":
                return tool_name
    return visible_tools[0]


def _tool_event_metadata(state: dict, tool_name: str) -> dict[str, object]:
    fallback = {
        "capability_id": "unknown",
        "provider_id": "unknown",
        "action": "read",
        "risks": ["read"],
    }
    registry = state.get("capabilityRegistry")
    runtime = state.get("toolRuntimeState")
    if not isinstance(registry, CapabilityRegistry) or not isinstance(runtime, ToolRuntimeState):
        return fallback
    runtime_tool = _runtime_tool(runtime, tool_name)
    if runtime_tool is None:
        return fallback
    try:
        capability = registry.by_id(runtime_tool.capabilityId)
    except KeyError:
        return {
            **fallback,
            "capability_id": runtime_tool.capabilityId,
            "provider_id": runtime_tool.providerId,
        }
    return {
        "capability_id": capability.capabilityId,
        "provider_id": capability.providerId,
        "action": "read",
        "risks": list(capability.risks),
    }


def _runtime_tool(runtime: ToolRuntimeState, tool_name: str) -> ToolRuntime | None:
    for tool in runtime.tools:
        if tool.toolName == tool_name:
            return tool
    return None


def _current_lookup_unavailable_error(state: dict) -> str:
    registry = state.get("capabilityRegistry")
    runtime = state.get("toolRuntimeState")
    hidden = state.get("hiddenToolsWithReasons", [])
    if not isinstance(registry, CapabilityRegistry) or not isinstance(runtime, ToolRuntimeState):
        return "capability_unavailable"

    hidden_reason_by_name = {
        item["tool_name"]: item["reason"]
        for item in hidden
        if isinstance(item, dict)
        and isinstance(item.get("tool_name"), str)
        and isinstance(item.get("reason"), str)
    }
    reasons: list[str] = []
    for tool in runtime.tools:
        try:
            capability = registry.by_id(tool.capabilityId)
        except KeyError:
            continue
        if capability.domain != "web":
            continue
        reason = hidden_reason_by_name.get(tool.toolName)
        if reason is not None:
            reasons.append(reason)

    if "provider_stopped" in reasons:
        return "provider_stopped"
    if "provider_error" in reasons:
        return "provider_error"
    if "disabled" in reasons:
        return "tool_disabled"
    return "capability_unavailable"
