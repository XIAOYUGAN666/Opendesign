from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from typing import TypeVar

from langchain.agents.middleware import ModelRequest, ModelResponse, wrap_model_call

from app.agent.params.middleware.runtime.context import coerce_runtime_context

WEB_SEARCH_TOOL_NAME = "web_search"
OPTIONAL_NATIVE_TOOL_NAMES = frozenset({WEB_SEARCH_TOOL_NAME})

ToolT = TypeVar("ToolT")


def _tool_name(tool: object) -> str:
    return str(getattr(tool, "name", ""))


def select_runtime_tools(
    tools: Sequence[ToolT],
    runtime_context: object,
) -> list[ToolT]:
    if coerce_runtime_context(runtime_context).web_search_enabled:
        return list(tools)
    return [
        tool
        for tool in tools
        if _tool_name(tool) not in OPTIONAL_NATIVE_TOOL_NAMES
    ]


def create_runtime_tool_selection_middleware():
    @wrap_model_call
    async def runtime_tool_selector(
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        filtered_tools = select_runtime_tools(
            request.tools,
            request.runtime.context,
        )
        return await handler(request.override(tools=filtered_tools))

    return runtime_tool_selector
