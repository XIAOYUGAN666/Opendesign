from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from typing import TypeVar

from langchain.agents.middleware import ModelRequest, ModelResponse, wrap_model_call

from src.agent.runtime.run_context import EffectiveRunContext

WEB_SEARCH_TOOL_NAME = "web_search"
OPTIONAL_NATIVE_TOOL_NAMES = frozenset({WEB_SEARCH_TOOL_NAME, "web_fetch"})

ToolT = TypeVar("ToolT")


def _tool_name(tool: object) -> str:
    return str(getattr(tool, "name", ""))


def select_runtime_tools(
    tools: Sequence[ToolT],
    effective: EffectiveRunContext | None,
) -> list[ToolT]:
    if isinstance(effective, EffectiveRunContext) and effective.web_access_enabled:
        return list(tools)
    return [
        tool
        for tool in tools
        if _tool_name(tool) not in OPTIONAL_NATIVE_TOOL_NAMES
    ]


def create_runtime_tool_selection_middleware(effective: EffectiveRunContext | None = None):
    @wrap_model_call
    async def runtime_tool_selector(
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        filtered_tools = select_runtime_tools(
            request.tools,
            effective,
        )
        return await handler(request.override(tools=filtered_tools))

    return runtime_tool_selector
