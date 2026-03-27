from __future__ import annotations

from typing import Any

from langchain_core.runnables.config import RunnableConfig

from app.runtime.config import SETTINGS
from app.runtime.model_router import MODEL_ROUTER
from app.tools.gateway import TOOL_GATEWAY, ToolGatewayError


def _configurable(config: RunnableConfig | None) -> dict[str, Any]:
    if not config:
        return {}
    value = config.get("configurable", {})
    if isinstance(value, dict):
        return value
    return {}


def classify_intent(state: dict[str, Any], config: RunnableConfig | None = None) -> dict[str, Any]:
    cfg = _configurable(config)
    if "intent" in cfg and isinstance(cfg["intent"], str):
        intent = cfg["intent"]
    else:
        text = state.get("input_text", "").lower()
        if any(keyword in text for keyword in ("规范", "条文", "code", "clause")):
            intent = "qa"
        else:
            intent = "design"

    return {
        "intent": intent,
        "status": "classified",
    }


def plan_tool_calls(state: dict[str, Any], config: RunnableConfig | None = None) -> dict[str, Any]:
    cfg = _configurable(config)

    raw_calls = cfg.get("tool_calls")
    if isinstance(raw_calls, list) and raw_calls:
        calls = raw_calls
    else:
        calls = SETTINGS.tool_profiles.get(state.get("intent", "design"), [])

    return {
        "planned_tool_calls": calls,
        "status": "planned",
    }


async def execute_tool_calls(state: dict[str, Any], config: RunnableConfig | None = None) -> dict[str, Any]:
    cfg = _configurable(config)
    calls = state.get("planned_tool_calls", [])
    mcp_servers = cfg.get("mcp_servers")
    if not isinstance(mcp_servers, dict):
        mcp_servers = SETTINGS.mcp_servers

    results: list[dict[str, object]] = []
    errors: list[str] = []

    for call in calls:
        if not isinstance(call, dict):
            errors.append(f"非法 tool call: {call}")
            continue

        server = str(call.get("server", "")).strip()
        tool = str(call.get("tool", "")).strip()
        args = call.get("args", {})
        if not server or not tool or not isinstance(args, dict):
            errors.append(f"非法 tool call 字段: {call}")
            continue

        try:
            result = await TOOL_GATEWAY.execute(
                server=server,
                tool=tool,
                args=args,
                mcp_servers=mcp_servers,
            )
            results.append(result)
        except ToolGatewayError as exc:
            errors.append(str(exc))

    updates: dict[str, Any] = {
        "tool_results": results,
        "status": "tools_executed",
    }
    if errors:
        updates["errors"] = errors
    return updates


async def compose_response(state: dict[str, Any], config: RunnableConfig | None = None) -> dict[str, Any]:
    cfg = _configurable(config)
    model = str(cfg.get("model", SETTINGS.default_model))
    user_input = str(state.get("input_text", ""))
    tool_results = state.get("tool_results", [])
    if not isinstance(tool_results, list):
        tool_results = []

    response = await MODEL_ROUTER.generate(
        model=model,
        user_input=user_input,
        tool_results=tool_results,
        planned_tool_calls=state.get("planned_tool_calls", []),
        model_policy=SETTINGS.model_policy,
    )

    return {
        "messages": [{"role": "assistant", "content": response}],
        "final_response": response,
        "status": "completed",
    }
