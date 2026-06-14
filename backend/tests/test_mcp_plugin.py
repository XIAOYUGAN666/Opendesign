from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Annotated

from langchain_core.messages import AIMessage
from langchain_core.tools import StructuredTool
from langgraph.graph import START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from typing_extensions import TypedDict

from app.capabilities.mcp import (
    MCP_CONNECT_TOOL_NAME,
    MCP_LIST_SERVERS_TOOL_NAME,
    build_mcp_control_tools,
    canonicalize_mcp_tool,
    load_mcp_tools,
)


class McpTestState(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    mcp_enabled_servers: list[str]


def _settings(**overrides):
    defaults = {
        "default_model": "mock:assistant",
        "mcp_servers": {},
        "model_policy": {
            "default_model": "mock:assistant",
            "complex_model": "mock:assistant",
            "fallback_models": ["mock:assistant"],
            "complexity": {"input_chars_threshold": 120},
        },
        "model_retry_policy": {
            "max_retries": 0,
            "initial_delay": 0,
            "backoff_factor": 1,
            "max_delay": 0,
        },
        "model_auto_fallback": False,
        "context_policy": {},
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def _invoke_tool(tool, state: dict):
    builder = StateGraph(McpTestState)
    builder.add_node("tools", ToolNode([tool]))
    builder.add_edge(START, "tools")
    graph = builder.compile()
    return asyncio.run(
        graph.ainvoke(
            state,
            {"configurable": {"thread_id": "mcp-tool-test"}},
        )
    )


def test_canonicalizes_mcp_tools_with_server_scoped_names_and_metadata():
    calls: list[str] = []

    def search_docs(query: str) -> str:
        calls.append(query)
        return f"found {query}"

    raw_tool = StructuredTool.from_function(
        func=search_docs,
        name="search/docs",
        description="Search project docs",
    )
    raw_tool.metadata = {"readOnlyHint": True, "title": "Search docs"}

    tool = canonicalize_mcp_tool(raw_tool, "docs.server")

    assert tool.name == "mcp__docs_server__search_docs"
    assert tool.metadata["mcp_server"] == "docs.server"
    assert tool.metadata["mcp_tool_name"] == "search/docs"
    assert tool.metadata["readOnlyHint"] is True
    assert tool.invoke({"query": "beam"}) == "found beam"
    assert calls == ["beam"]


def test_load_mcp_tools_discovers_each_enabled_server_with_canonical_names(monkeypatch):
    calls: list[str | None] = []

    docs_tool = StructuredTool.from_function(
        func=lambda query: query,
        name="search_docs",
        description="Search docs",
    )
    docs_tool.metadata = {"readOnlyHint": True}
    design_tool = StructuredTool.from_function(
        func=lambda item: item,
        name="create_item",
        description="Create item",
    )
    design_tool.metadata = {"destructiveHint": True}

    class FakeClient:
        def __init__(self, servers):
            self.servers = servers

        async def get_tools(self, server_name: str | None = None):
            calls.append(server_name)
            return {
                "docs": [docs_tool],
                "design": [design_tool],
            }.get(server_name, [])

    monkeypatch.setattr("app.capabilities.mcp.MultiServerMCPClient", FakeClient)
    settings = _settings(
        mcp_servers={
            "docs": {
                "enabled": False,
                "transport": "http",
                "url": "http://127.0.0.1:18000/mcp",
            },
            "design": {
                "enabled": True,
                "transport": "http",
                "url": "http://127.0.0.1:18001/mcp",
            },
        }
    )

    tools = asyncio.run(load_mcp_tools(settings, force_enabled_names={"docs"}))

    assert [tool.name for tool in tools] == [
        "mcp__docs__search_docs",
        "mcp__design__create_item",
    ]
    assert calls == ["docs", "design"]
    assert tools[0].metadata["mcp_server"] == "docs"
    assert tools[1].metadata["mcp_server"] == "design"


def test_mcp_connect_tool_updates_connected_server_state():
    settings = _settings(
        mcp_servers={
            "docs": {
                "enabled": False,
                "transport": "http",
                "url": "http://127.0.0.1:18000/mcp",
            }
        }
    )
    tools = build_mcp_control_tools(settings)
    by_name = {tool.name: tool for tool in tools}
    assert set(by_name) == {MCP_CONNECT_TOOL_NAME, MCP_LIST_SERVERS_TOOL_NAME}

    ai_message = AIMessage(
        content="",
        tool_calls=[
            {
                "name": MCP_CONNECT_TOOL_NAME,
                "args": {"server": "docs"},
                "id": "mcp-connect-1",
            }
        ],
    )

    result = _invoke_tool(
        by_name[MCP_CONNECT_TOOL_NAME],
        {"messages": [ai_message], "mcp_enabled_servers": ["existing"]},
    )

    assert result["mcp_enabled_servers"] == ["existing", "docs"]
    assert result["messages"][-1].name == MCP_CONNECT_TOOL_NAME
    assert "docs" in result["messages"][-1].content


def test_mcp_connect_rejects_unknown_servers_without_state_update():
    settings = _settings(mcp_servers={"docs": {"transport": "http", "url": "http://x/mcp"}})
    connect_tool = next(
        tool for tool in build_mcp_control_tools(settings) if tool.name == MCP_CONNECT_TOOL_NAME
    )
    ai_message = AIMessage(
        content="",
        tool_calls=[
            {
                "name": MCP_CONNECT_TOOL_NAME,
                "args": {"server": "missing"},
                "id": "mcp-connect-1",
            }
        ],
    )

    result = _invoke_tool(connect_tool, {"messages": [ai_message], "mcp_enabled_servers": []})

    assert result["mcp_enabled_servers"] == []
    assert "未配置" in result["messages"][-1].content
