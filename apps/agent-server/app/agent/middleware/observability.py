from __future__ import annotations

import json
from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain.agents.middleware.types import ToolCallRequest
from langchain_core.messages import ToolMessage


class GovernanceObservabilityMiddleware(AgentMiddleware):
    tools = ()

    def wrap_tool_call(self, request: ToolCallRequest, handler: Any) -> Any:
        try:
            result = handler(request)
        except Exception as error:
            _record_tool_event(request, "error", _error_class(error), str(error))
            raise
        _record_tool_event(request, _outcome(result), _message_error_class(result), "")
        return result

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Any) -> Any:
        try:
            result = await handler(request)
        except Exception as error:
            _record_tool_event(request, "error", _error_class(error), str(error))
            raise
        _record_tool_event(request, _outcome(result), _message_error_class(result), "")
        return result


def _record_tool_event(
    request: ToolCallRequest,
    outcome: str,
    error_class: str | None,
    reason: str,
) -> None:
    request.state.setdefault("toolEvents", []).append(
        {
            **_metadata(request),
            "outcome": outcome,
            "reason": reason,
            "error_class": error_class,
        }
    )


def _metadata(request: ToolCallRequest) -> dict[str, object]:
    name = request.tool_call["name"]
    metadata = request.state.get("toolMetadataByName", {}).get(name, {})
    return {
        "tool_name": name,
        "capability_id": metadata.get("capability_id", "unknown"),
        "provider_id": metadata.get("provider_id", "unknown"),
        "action": metadata.get("action", "unknown"),
        "risks": metadata.get("risks", []),
    }


def _outcome(result: object) -> str:
    if isinstance(result, ToolMessage):
        return "error" if result.status == "error" else "success"
    return "success"


def _message_error_class(result: object) -> str | None:
    if not isinstance(result, ToolMessage) or result.status != "error":
        return None
    try:
        payload = json.loads(str(result.content))
    except json.JSONDecodeError:
        return None
    value = payload.get("errorClass") if isinstance(payload, dict) else None
    return value if isinstance(value, str) else None


def _error_class(error: BaseException) -> str:
    value = getattr(error, "error_class", None)
    return value if isinstance(value, str) else "unexpected_error"
