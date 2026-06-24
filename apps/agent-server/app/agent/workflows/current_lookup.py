from __future__ import annotations

from typing import Any

from app.agent.models import AgentRuntimeContext
from app.agent.workflows.current_lookup_query import (
    build_current_lookup_query,
    last_user_text,
)


async def current_lookup_workflow(state: dict) -> dict:
    visible_tools = list(state.get("visibleToolNames", []))
    if not visible_tools:
        return {
            "finalResponse": "请求未执行：capability_unavailable",
            "errorClass": "capability_unavailable",
            "toolCallCounts": {},
            "queryRewriteCount": 0,
        }

    tool_name = visible_tools[0]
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
                    "outcome": "error",
                    "error_class": error_class,
                    "reason": str(exc),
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
                "outcome": "success",
                "reason": "current lookup executed once",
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
    text = str(exc).lower()
    if isinstance(exc, OSError) or "ssl" in text or "connection" in text:
        return "network_error"
    return "unexpected_error"


def _stringify_result(result: Any) -> str:
    if isinstance(result, dict) and "answer" in result:
        return str(result["answer"])
    return str(result)
