from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest
from langchain_core.tools import tool
from langgraph.runtime import Runtime

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.middleware.runtime_tools import (
    create_runtime_tool_selection_middleware,
    select_runtime_tools,
)


@tool
def web_search(query: str) -> str:
    """Search test web."""
    return query


@tool
def read_status() -> str:
    """Read test MCP status."""
    return "ok"


@tool
def write_todos() -> str:
    """Represent a Deep Agents built-in tool name in tests."""
    return "ok"


def names(tools: list[Any]) -> list[str]:
    return [tool.name for tool in tools]


def test_select_runtime_tools_hides_web_search_by_default() -> None:
    selected = select_runtime_tools(
        [web_search, read_status, write_todos],
        AgentRuntimeContext(),
    )

    assert names(selected) == ["read_status", "write_todos"]


def test_select_runtime_tools_keeps_web_search_when_feature_flag_enabled() -> None:
    selected = select_runtime_tools(
        [web_search, read_status, write_todos],
        AgentRuntimeContext(feature_flags=("web_search",)),
    )

    assert names(selected) == ["web_search", "read_status", "write_todos"]


def test_select_runtime_tools_accepts_dict_runtime_context() -> None:
    selected = select_runtime_tools(
        [web_search, read_status],
        {"feature_flags": ["web_search"]},
    )

    assert names(selected) == ["web_search", "read_status"]


@pytest.mark.asyncio
async def test_runtime_tool_selection_middleware_calls_handler_with_filtered_tools() -> None:
    @dataclass
    class FakeRequest:
        runtime: Runtime
        tools: list[Any]

        def override(self, **kwargs: Any) -> "FakeRequest":
            return FakeRequest(
                runtime=kwargs.get("runtime", self.runtime),
                tools=kwargs.get("tools", self.tools),
            )

    middleware = create_runtime_tool_selection_middleware()
    request = FakeRequest(
        runtime=Runtime(context=AgentRuntimeContext()),
        tools=[web_search, read_status],
    )

    async def handler(updated_request: FakeRequest) -> list[str]:
        return names(updated_request.tools)

    assert "wrap_model_call" not in type(middleware).__dict__
    assert "awrap_model_call" in type(middleware).__dict__

    assert await middleware.awrap_model_call(request, handler) == ["read_status"]
