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
    RuntimeMCPToolsMiddleware,
    build_rfem_mcp_server_config,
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
