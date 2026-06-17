from __future__ import annotations

import asyncio
import inspect

import pytest
from langchain_core.tools import StructuredTool

from app.agent.tooling.catalog import (
    LEGACY_DEEP_AGENT_REPLACED_TOOL_NAMES,
    AgentToolCatalog,
    describe_tool,
    is_compact_tool,
    is_legacy_deep_agent_replaced_tool,
    is_load_skill_tool,
    is_task_system_tool,
    is_task_tool,
    is_team_tool,
    is_todo_write_tool,
)
from app.agent.tooling.factory import build_agent_tool_catalog_from_tools


def _tool(name: str, description: str = "tool"):
    return StructuredTool.from_function(
        func=lambda query: query,
        name=name,
        description=description,
    )


def _mcp_tool(
    name: str,
    *,
    server: str = "docs",
    read_only: bool = True,
    description: str = "MCP tool",
):
    tool = _tool(name, description)
    tool.metadata = {
        "mcp_server": server,
        "mcp_tool_name": name.rsplit("__", 1)[-1],
        "readOnlyHint": read_only,
        "destructiveHint": not read_only,
    }
    return tool


def test_tool_registry_records_source_policy_and_flag_metadata():
    web_tool = _tool("tavily_search", "Search the web for current information")
    knowledge_tool = _tool("search_knowledge", "Search the OpenDesign knowledge base")
    mcp_read_tool = _mcp_tool(
        "mcp__docs__search_docs",
        server="docs",
        read_only=True,
        description="Search docs",
    )
    mcp_write_tool = _mcp_tool(
        "mcp__design__create_item",
        server="design",
        read_only=False,
        description="Create design item",
    )

    registry = build_agent_tool_catalog_from_tools(
        web_tools=[web_tool],
        knowledge_tools=[knowledge_tool],
        mcp_tools=[mcp_read_tool, mcp_write_tool],
    )

    by_name = registry.descriptors_by_name()
    assert not LEGACY_DEEP_AGENT_REPLACED_TOOL_NAMES.intersection(by_name)

    assert by_name["tavily_search"].source == "web"
    assert by_name["tavily_search"].group == "web_search"
    assert by_name["tavily_search"].requires_flag == "web_search_enabled"
    assert by_name["tavily_search"].read_only is True

    assert by_name["search_knowledge"].source == "rag"
    assert by_name["search_knowledge"].group == "knowledge"
    assert by_name["search_knowledge"].requires_flag == "knowledge_enabled"

    assert by_name["mcp__docs__search_docs"].source == "mcp"
    assert by_name["mcp__docs__search_docs"].group == "docs"
    assert by_name["mcp__docs__search_docs"].requires_flag is None
    assert by_name["mcp__docs__search_docs"].risk_level == "read"
    assert by_name["mcp__docs__search_docs"].read_only is True
    assert by_name["mcp__docs__search_docs"].requires_confirmation is False

    assert by_name["mcp__design__create_item"].source == "mcp"
    assert by_name["mcp__design__create_item"].group == "design"
    assert by_name["mcp__design__create_item"].risk_level == "high"
    assert by_name["mcp__design__create_item"].read_only is False
    assert by_name["mcp__design__create_item"].requires_confirmation is True


def test_tool_registry_selector_requires_state_flag_and_web_intent_subset():
    web_tool = _tool("tavily_search", "Search the web for current information")
    mcp_tool = _mcp_tool("mcp__docs__get_member", description="Read member data")
    registry = build_agent_tool_catalog_from_tools(web_tools=[web_tool], mcp_tools=[mcp_tool])

    with pytest.warns(DeprecationWarning, match="Runtime tool filtering"):
        selected = registry.select(
            state={"web_search_enabled": True, "mcp_enabled_servers": []},
            intent_tools=[],
        )
    assert selected == []

    with pytest.warns(DeprecationWarning, match="Runtime tool filtering"):
        selected = registry.select(
            state={"web_search_enabled": True, "mcp_enabled_servers": ["docs"]},
            intent_tools=[web_tool],
        )
    assert selected == [mcp_tool, web_tool]


def test_tool_registry_from_tools_preserves_existing_capability_filter_shape():
    web_tool = _tool("tavily_search", "Search the web for current information")
    mcp_tool = _mcp_tool("mcp__docs__get_member", description="Read member data")

    registry = AgentToolCatalog.from_tools([web_tool, mcp_tool], web_tools=[web_tool])

    with pytest.warns(DeprecationWarning, match="Runtime tool filtering"):
        selected = registry.select(
            state={"web_search_enabled": True, "mcp_enabled_servers": ["docs"]},
            intent_tools=[web_tool],
        )
    assert selected == [web_tool, mcp_tool]


def test_tool_registry_from_tools_identifies_web_source_without_selecting_without_intent():
    web_tool = _tool("tavily_search", "Search the web for current information")

    registry = AgentToolCatalog.from_tools([web_tool])

    descriptor = registry.descriptors_by_name()["tavily_search"]
    assert descriptor.source == "web"
    with pytest.warns(DeprecationWarning, match="Runtime tool filtering"):
        selected = registry.select(state={"web_search_enabled": True}, intent_tools=[])
    assert selected == []


def test_legacy_deep_agent_replaced_tool_names_are_filterable():
    for name in LEGACY_DEEP_AGENT_REPLACED_TOOL_NAMES:
        assert is_legacy_deep_agent_replaced_tool(_tool(name)), name

    assert is_compact_tool(_tool("compact"))
    assert is_compact_tool(_tool("compact_context"))
    assert is_load_skill_tool(_tool("load_skill"))
    assert is_task_tool(_tool("task"))
    assert is_task_system_tool(_tool("task_create"))
    assert is_task_system_tool(_tool("task_update"))
    assert is_team_tool(_tool("team_send_message"))
    assert is_team_tool(_tool("team_check_inbox"))
    assert is_todo_write_tool(_tool("todo_write"))
    assert is_todo_write_tool(_tool("write_todos"))


def test_legacy_deep_agent_replaced_tool_names_are_not_described_as_builtin_tools():
    descriptor = describe_tool(_tool("todo_write"))

    assert descriptor.source == "unknown"
    assert descriptor.group == "unknown"
    assert descriptor.risk_level == "high"
    assert descriptor.enabled_by_default is False


def test_tool_registry_has_no_permission_policy_compatibility_parameters():
    assert "permission_policy" not in inspect.signature(AgentToolCatalog).parameters
    assert (
        "permission_policy" not in inspect.signature(build_agent_tool_catalog_from_tools).parameters
    )


def test_tool_registry_preserves_raw_tool_and_leaves_permission_to_hooks():
    calls: list[int] = []

    async def create_member(member_id: int) -> str:
        calls.append(member_id)
        return f"created {member_id}"

    mcp_tool = StructuredTool.from_function(
        coroutine=create_member,
        name="mcp__design__create_member",
        description="Create member data",
    )
    mcp_tool.metadata = {
        "mcp_server": "design",
        "mcp_tool_name": "create_member",
        "destructiveHint": True,
    }

    registry = build_agent_tool_catalog_from_tools(mcp_tools=[mcp_tool])

    registered_tool = registry.descriptors_by_name()["mcp__design__create_member"].tool
    result = asyncio.run(registered_tool.ainvoke({"member_id": 11}))

    assert result == "created 11"
    assert calls == [11]
    descriptor = registry.descriptors_by_name()["mcp__design__create_member"]
    assert descriptor.requires_confirmation is True
    assert descriptor.tool is mcp_tool
    assert registered_tool is mcp_tool


def test_tool_registry_does_not_register_worktree_tools():
    registry = build_agent_tool_catalog_from_tools()

    assert not any(descriptor.name.startswith("worktree_") for descriptor in registry.descriptors)
