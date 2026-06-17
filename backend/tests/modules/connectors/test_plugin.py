from __future__ import annotations

from types import SimpleNamespace

from langchain_core.tools import StructuredTool

from app.integrations.mcp import (
    MCP_CONNECT_TOOL_NAME,
    MCP_LIST_SERVERS_TOOL_NAME,
    canonicalize_mcp_tool,
    load_mcp_tools,
)
from app.modules.connectors.agent_tools import build_mcp_control_tools


def _settings(**overrides):
    defaults = {
        "default_model": "openai:gpt-5.4-mini",
        "mcp_servers": {},
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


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


async def _load_test_mcp_tools(settings):
    return await load_mcp_tools(settings, force_enabled_names={"docs"})


def test_load_mcp_tools_discovers_each_enabled_server_with_canonical_names(monkeypatch):
    import asyncio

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

    monkeypatch.setattr("app.integrations.mcp.client.MultiServerMCPClient", FakeClient)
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

    tools = asyncio.run(_load_test_mcp_tools(settings))

    assert [tool.name for tool in tools] == [
        "mcp__docs__search_docs",
        "mcp__design__create_item",
    ]
    assert calls == ["docs", "design"]
    assert tools[0].metadata["mcp_server"] == "docs"
    assert tools[1].metadata["mcp_server"] == "design"


def test_mcp_control_tools_are_not_exposed_to_the_model():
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
    names = {tool.name for tool in tools}

    assert MCP_CONNECT_TOOL_NAME not in names
    assert MCP_LIST_SERVERS_TOOL_NAME not in names
    assert tools == []
