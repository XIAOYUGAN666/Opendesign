from __future__ import annotations

from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain.agents.middleware.types import ToolCallRequest


class GovernanceObservabilityMiddleware(AgentMiddleware):
    tools = ()

    def wrap_tool_call(self, request: ToolCallRequest, handler: Any) -> Any:
        return handler(request)

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Any) -> Any:
        return await handler(request)
