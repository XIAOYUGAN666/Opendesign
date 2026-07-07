from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest
from langchain_core.messages import ToolMessage
from langchain_core.tools import tool
from langgraph.runtime import Runtime

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.middleware.runtime_mcp import (
    HITLDecisionError,
    McpReviewPolicy,
    RFEM_MCP_ENDPOINT,
    RFEM_MCP_SERVER_NAME,
    RFEM_MCP_TOOL_NAMES,
    RuntimeMCPToolsMiddleware,
    build_rfem_mcp_server_config,
    create_local_mcp_http_client,
    policy_from_metadata,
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


@dataclass
class FakeToolRequest:
    tool_call: dict[str, Any]
    tool: Any | None = None

    def override(self, **kwargs: Any) -> "FakeToolRequest":
        return FakeToolRequest(
            tool_call=kwargs.get("tool_call", self.tool_call),
            tool=kwargs.get("tool", self.tool),
        )


def tool_names(tools: list[Any]) -> list[str]:
    return [tool.name for tool in tools]


def test_rfem_mcp_server_config_is_fixed() -> None:
    config = build_rfem_mcp_server_config()
    assert set(config) == {RFEM_MCP_SERVER_NAME}
    server = config[RFEM_MCP_SERVER_NAME]
    assert server["transport"] == "http"
    assert server["url"] == RFEM_MCP_ENDPOINT
    assert server["httpx_client_factory"] is create_local_mcp_http_client
    assert RFEM_MCP_ENDPOINT == "http://127.0.0.1:8765/mcp"


def test_rfem_mcp_tool_names_match_current_provider_contract() -> None:
    assert RFEM_MCP_TOOL_NAMES == {
        "health_check",
        "inspect_rfem_api",
        "run_rfem_script",
    }


@pytest.mark.asyncio
async def test_local_mcp_http_client_ignores_system_proxy_settings() -> None:
    client = create_local_mcp_http_client()
    try:
        assert getattr(client, "_trust_env") is False
    finally:
        await client.aclose()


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


@pytest.mark.asyncio
async def test_awrap_tool_call_passes_non_rfem_tool_when_mcp_unavailable() -> None:
    middleware = RuntimeMCPToolsMiddleware(
        client_factory=lambda: FakeClient(ConnectionError("down"))
    )
    request = FakeToolRequest(
        tool_call={
            "name": "static_tool",
            "args": {},
            "id": "call-1",
            "type": "tool_call",
        },
        tool=static_tool,
    )

    async def handler(updated: FakeToolRequest) -> ToolMessage:
        return ToolMessage(
            content=f"handled {updated.tool_call['name']}",
            tool_call_id=str(updated.tool_call["id"]),
            name=str(updated.tool_call["name"]),
            status="success",
        )

    result = await middleware.awrap_tool_call(request, handler)

    assert isinstance(result, ToolMessage)
    assert result.content == "handled static_tool"
    assert result.status == "success"


@pytest.mark.asyncio
async def test_awrap_tool_call_reports_known_rfem_tool_when_mcp_unavailable() -> None:
    middleware = RuntimeMCPToolsMiddleware(
        client_factory=lambda: FakeClient(ConnectionError("down"))
    )
    request = FakeToolRequest(
        tool_call={
            "name": "health_check",
            "args": {},
            "id": "call-1",
            "type": "tool_call",
        }
    )

    async def handler(_: FakeToolRequest) -> ToolMessage:
        raise AssertionError("RFEM MCP calls should not fall through when unavailable")

    result = await middleware.awrap_tool_call(request, handler)

    assert isinstance(result, ToolMessage)
    assert result.tool_call_id == "call-1"
    assert result.status == "error"
    assert "RFEM MCP server is unavailable" in str(result.content)


def test_policy_allows_readonly_without_interrupt() -> None:
    assert policy_from_metadata({"readOnlyHint": True}) == McpReviewPolicy(
        should_interrupt=False,
        allowed_decisions=(),
    )


def test_policy_allows_edit_for_non_destructive_writes() -> None:
    assert policy_from_metadata(
        {"readOnlyHint": False, "destructiveHint": False}
    ) == McpReviewPolicy(
        should_interrupt=True,
        allowed_decisions=("approve", "edit", "reject"),
    )


def test_policy_denies_edit_for_destructive_or_missing_metadata() -> None:
    assert policy_from_metadata(
        {"readOnlyHint": False, "destructiveHint": True}
    ) == McpReviewPolicy(
        should_interrupt=True,
        allowed_decisions=("approve", "reject"),
    )
    assert policy_from_metadata({}) == McpReviewPolicy(
        should_interrupt=True,
        allowed_decisions=("approve", "reject"),
    )


def test_reject_decision_returns_tool_message() -> None:
    middleware = RuntimeMCPToolsMiddleware(
        client_factory=lambda: FakeClient([dynamic_tool]),
        interrupt_fn=lambda payload: {"decisions": [{"type": "reject"}]},
    )
    result = middleware.apply_human_decision(
        tool_call={
            "name": "dynamic_tool",
            "args": {},
            "id": "call-1",
            "type": "tool_call",
        },
        policy=McpReviewPolicy(
            should_interrupt=True,
            allowed_decisions=("approve", "reject"),
        ),
        metadata={"title": "Dynamic Tool"},
    )

    assert isinstance(result, ToolMessage)
    assert result.tool_call_id == "call-1"
    assert result.status == "error"
    assert "rejected" in str(result.content).lower()


def test_respond_decision_is_invalid_for_rfem_tools() -> None:
    middleware = RuntimeMCPToolsMiddleware(
        client_factory=lambda: FakeClient([dynamic_tool]),
        interrupt_fn=lambda payload: {"decisions": [{"type": "respond"}]},
    )

    with pytest.raises(HITLDecisionError, match="respond"):
        middleware.apply_human_decision(
            tool_call={
                "name": "dynamic_tool",
                "args": {},
                "id": "call-1",
                "type": "tool_call",
            },
            policy=McpReviewPolicy(
                should_interrupt=True,
                allowed_decisions=("approve", "reject"),
            ),
            metadata={"title": "Dynamic Tool"},
        )


def test_edit_cannot_change_tool_name() -> None:
    middleware = RuntimeMCPToolsMiddleware(
        client_factory=lambda: FakeClient([dynamic_tool]),
        interrupt_fn=lambda payload: {
            "decisions": [
                {
                    "type": "edit",
                    "edited_action": {
                        "name": "other_tool",
                        "args": {},
                    },
                }
            ]
        },
    )

    with pytest.raises(HITLDecisionError, match="tool name"):
        middleware.apply_human_decision(
            tool_call={
                "name": "dynamic_tool",
                "args": {"value": 1},
                "id": "call-1",
                "type": "tool_call",
            },
            policy=McpReviewPolicy(
                should_interrupt=True,
                allowed_decisions=("approve", "edit", "reject"),
            ),
            metadata={"title": "Dynamic Tool"},
        )
