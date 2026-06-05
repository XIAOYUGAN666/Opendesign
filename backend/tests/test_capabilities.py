from __future__ import annotations

from langchain_core.tools import StructuredTool

from app.agent.tools.capabilities import select_tools_for_state


def _tool(name: str, description: str = "tool"):
    return StructuredTool.from_function(
        func=lambda query: query,
        name=name,
        description=description,
    )


def _mcp_tool(name: str, server: str = "docs"):
    tool = _tool(name, "Read MCP data")
    tool.metadata = {
        "mcp_server": server,
        "mcp_tool_name": name.rsplit("__", 1)[-1],
        "readOnlyHint": True,
    }
    return tool


def test_capability_filter_hides_dlubal_and_mcp_tools_by_default():
    tools = [
        _tool("search_dlubal_knowledge", "Search the Dlubal knowledge base"),
        _mcp_tool("mcp__docs__get_member"),
        _tool("tavily_search", "Search the web"),
    ]

    selected = select_tools_for_state(
        state={"messages": []},
        tools=tools,
        web_tools=[],
    )

    assert selected == []


def test_capability_filter_exposes_thread_enabled_tools():
    dlubal_tool = _tool("search_dlubal_knowledge", "Search the Dlubal knowledge base")
    mcp_tool = _mcp_tool("mcp__docs__get_member")

    selected = select_tools_for_state(
        state={
            "messages": [],
            "dlubal_knowledge_enabled": True,
            "mcp_enabled_servers": ["docs"],
        },
        tools=[dlubal_tool, mcp_tool],
        web_tools=[],
    )

    assert selected == [dlubal_tool, mcp_tool]


def test_capability_filter_requires_web_search_switch_for_web_tools():
    web_tool = _tool("tavily_search", "Search the web for current information")

    disabled = select_tools_for_state(
        state={"messages": [], "web_search_enabled": False},
        tools=[web_tool],
        web_tools=[web_tool],
    )
    enabled = select_tools_for_state(
        state={"messages": [], "web_search_enabled": True},
        tools=[web_tool],
        web_tools=[web_tool],
    )

    assert disabled == []
    assert enabled == [web_tool]
