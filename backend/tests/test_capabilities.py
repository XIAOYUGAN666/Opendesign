from __future__ import annotations

from langchain_core.tools import StructuredTool

from app.agent.capabilities import select_tools_for_state


def _tool(name: str, description: str = "tool"):
    return StructuredTool.from_function(
        func=lambda query: query,
        name=name,
        description=description,
    )


def test_capability_filter_hides_dlubal_and_rfem_tools_by_default():
    tools = [
        _tool("search_dlubal_knowledge", "Search the Dlubal knowledge base"),
        _tool("rfem_get_member", "Read RFEM member data"),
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
    rfem_tool = _tool("rfem_get_member", "Read RFEM member data")

    selected = select_tools_for_state(
        state={
            "messages": [],
            "dlubal_knowledge_enabled": True,
            "rfem_mcp_enabled": True,
        },
        tools=[dlubal_tool, rfem_tool],
        web_tools=[],
    )

    assert selected == [dlubal_tool, rfem_tool]
