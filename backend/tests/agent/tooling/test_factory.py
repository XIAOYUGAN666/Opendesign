from __future__ import annotations

from langchain_core.tools import tool

from app.agent.tooling.factory import build_agent_tool_catalog_from_tools


@tool
def search_knowledge(query: str) -> str:
    """Search the OpenDesign knowledge base."""

    return query


@tool
def mcp_list_connectors() -> str:
    """List configured MCP connectors."""

    return "[]"


def test_build_agent_tool_catalog_registers_supplied_tool_groups():
    catalog = build_agent_tool_catalog_from_tools(
        builtin_tools=[mcp_list_connectors],
        knowledge_tools=[search_knowledge],
    )

    descriptors = catalog.descriptors_by_name()

    assert set(descriptors) == {"mcp_list_connectors", "search_knowledge"}
    assert descriptors["mcp_list_connectors"].source == "builtin"
    assert descriptors["mcp_list_connectors"].enabled_by_default is True
    assert descriptors["search_knowledge"].source == "rag"
    assert descriptors["search_knowledge"].requires_flag == "knowledge_enabled"


def test_build_agent_tool_catalog_does_not_load_runtime_mcp_tools():
    catalog = build_agent_tool_catalog_from_tools()

    assert catalog.tools == []
