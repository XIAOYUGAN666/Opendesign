from __future__ import annotations

from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain.agents.middleware.types import ToolCallRequest
from langchain_core.messages import ToolMessage


class ToolBudgetMiddleware(AgentMiddleware):
    tools = ()

    def __init__(self, max_tool_calls: int) -> None:
        self.max_tool_calls = max_tool_calls

    def guard(self, request: ToolCallRequest) -> ToolMessage | None:
        counts = request.state.get("toolCallCounts", {})
        total = sum(int(value) for value in counts.values())
        if total < self.max_tool_calls:
            return None
        name = request.tool_call["name"]
        return ToolMessage(
            content=f"Tool budget exhausted before calling {name}.",
            tool_call_id=request.tool_call["id"],
            name=name,
            status="error",
        )

    def wrap_tool_call(self, request: ToolCallRequest, handler: Any) -> Any:
        rejected = self.guard(request)
        if rejected is not None:
            return rejected
        return handler(request)
