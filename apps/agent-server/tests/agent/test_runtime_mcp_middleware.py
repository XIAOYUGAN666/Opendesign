from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest
from langchain_core.tools import tool
from langgraph.runtime import Runtime

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.middleware.runtime_mcp import (
    RFEM_MCP_ENDPOINT,
    RFEM_MCP_SERVER_NAME,
    RuntimeMCPToolsMiddleware,
    build_rfem_mcp_server_config,
)


@tool
def static_tool() -> str:
    """Static tool."""
    return "static"


@tool
def dynamic_tool() -> str:
    """Dynamic MCP tool."""
    return "dynamic"


@dataclass
class FakeModelRequest:
    runtime: Runtime
    tools: list[Any]

    def override(self, **kwargs: Any) -> "FakeModelRequest":
        return FakeModelRequest(
            runtime=kwargs.get("runtime", self.runtime),
            tools=kwargs.get("tools", self.tools),
        )


class FakeClient:
    def __init__(self, tools: list[Any] | Exception) -> None:
        self.tools = tools

    async def get_tools(self) -> list[Any]:
        if isinstance(self.tools, Exception):
            raise self.tools
        return self.tools


def tool_names(tools: list[Any]) -> list[str]:
    return [tool.name for tool in tools]


def test_rfem_mcp_server_config_is_fixed() -> None:
    assert build_rfem_mcp_server_config() == {
        RFEM_MCP_SERVER_NAME: {
            "transport": "http",
            "url": RFEM_MCP_ENDPOINT,
        }
    }
    assert RFEM_MCP_ENDPOINT == "http://127.0.0.1:8765/mcp"


@pytest.mark.asyncio
async def test_awrap_model_call_injects_runtime_mcp_tools() -> None:
    middleware = RuntimeMCPToolsMiddleware(
        client_factory=lambda: FakeClient([dynamic_tool])
    )
    request = FakeModelRequest(
        runtime=Runtime(context=AgentRuntimeContext()),
        tools=[static_tool],
    )

    async def handler(updated: FakeModelRequest) -> list[str]:
        return tool_names(updated.tools)

    assert await middleware.awrap_model_call(request, handler) == [
        "static_tool",
        "dynamic_tool",
    ]


@pytest.mark.asyncio
async def test_awrap_model_call_ignores_unavailable_endpoint() -> None:
    middleware = RuntimeMCPToolsMiddleware(
        client_factory=lambda: FakeClient(ConnectionError("down"))
    )
    request = FakeModelRequest(
        runtime=Runtime(context=AgentRuntimeContext()),
        tools=[static_tool],
    )

    async def handler(updated: FakeModelRequest) -> list[str]:
        return tool_names(updated.tools)

    assert await middleware.awrap_model_call(request, handler) == ["static_tool"]
