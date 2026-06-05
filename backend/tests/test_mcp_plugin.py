from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Annotated

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import StructuredTool
from langgraph.graph import START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from typing_extensions import TypedDict

from app.agent import graph as agent_graph
from app.agent import nodes as agent_nodes
from app.agent.tools.mcp import (
    MCP_CONNECT_TOOL_NAME,
    MCP_LIST_SERVERS_TOOL_NAME,
    McpToolProvider,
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

    monkeypatch.setattr("app.agent.tools.mcp.MultiServerMCPClient", FakeClient)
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


def test_build_graph_binds_and_executes_connected_mcp_tools(monkeypatch):
    calls: list[str] = []
    search_tool = StructuredTool.from_function(
        func=lambda query: calls.append(query) or f"docs:{query}",
        name="mcp__docs__search",
        description="Search docs",
    )
    search_tool.metadata = {
        "mcp_server": "docs",
        "mcp_tool_name": "search",
        "readOnlyHint": True,
    }

    class FakeProvider(McpToolProvider):
        async def tools_for_state(self, state):
            if "docs" in state.get("mcp_enabled_servers", []):
                return [search_tool]
            return []

    class ParentRunnable:
        def __init__(self) -> None:
            self.calls = 0

        async def ainvoke(self, messages):
            self.calls += 1
            if self.calls == 1:
                return AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "mcp__docs__search",
                            "args": {"query": "beam"},
                            "id": "mcp-call-1",
                        }
                    ],
                )
            assert any(
                isinstance(message, ToolMessage)
                and message.name == "mcp__docs__search"
                and message.content == "docs:beam"
                for message in messages
            )
            return AIMessage(content="final")

    parent_runnable = ParentRunnable()
    captured_tool_names: list[list[str]] = []

    def fake_bind_tools(model, tools):
        captured_tool_names.append([tool.name for tool in tools])
        return parent_runnable

    monkeypatch.setattr(agent_nodes, "bind_tools", fake_bind_tools)
    graph = agent_graph._build_graph(
        [],
        settings=_settings(),
        mcp_tool_provider=FakeProvider(_settings()),
    )

    result = asyncio.run(
        graph.ainvoke(
            {
                "messages": [HumanMessage(content="search docs")],
                "mcp_enabled_servers": ["docs"],
            },
            {"configurable": {"thread_id": "mcp-dynamic-thread"}},
        )
    )

    assert result["messages"][-1].content == "final"
    assert calls == ["beam"]
    assert captured_tool_names == [["mcp__docs__search"], ["mcp__docs__search"]]
