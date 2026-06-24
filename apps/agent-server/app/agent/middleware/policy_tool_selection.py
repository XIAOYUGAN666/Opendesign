from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest


class PolicyToolSelectionMiddleware(AgentMiddleware):
    tools = ()

    def __init__(self, visible_names: Callable[[dict], set[str]]) -> None:
        self.visible_names = visible_names

    def wrap_model_call(self, request: ModelRequest, handler: Any) -> Any:
        allowed = self.visible_names(request.state)
        filtered = [
            tool for tool in request.tools if getattr(tool, "name", None) in allowed
        ]
        return handler(request.override(tools=filtered))

    async def awrap_model_call(self, request: ModelRequest, handler: Any) -> Any:
        allowed = self.visible_names(request.state)
        filtered = [
            tool for tool in request.tools if getattr(tool, "name", None) in allowed
        ]
        return await handler(request.override(tools=filtered))
