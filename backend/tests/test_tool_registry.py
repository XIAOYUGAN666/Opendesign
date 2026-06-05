from __future__ import annotations

import asyncio
import inspect

from langchain_core.tools import StructuredTool

from app.agent.runtime.team import AgentTeamManager, AgentTeamStore
from app.agent.tools.compact import COMPACT_TOOL_NAME
from app.agent.tools.registry import ToolRegistry, build_tool_registry
from app.agent.tools.skills import LOAD_SKILL_TOOL_NAME
from app.agent.tools.task_system import TASK_SYSTEM_TOOL_NAMES
from app.agent.tools.tasks import TASK_TOOL_NAME
from app.agent.tools.team import (
    TEAM_CHECK_INBOX_TOOL_NAME,
    TEAM_SEND_MESSAGE_TOOL_NAME,
    TEAM_SPAWN_TEAMMATE_TOOL_NAME,
    TEAM_TOOL_NAMES,
)
from app.agent.tools.todos import TODO_WRITE_TOOL_NAME
from app.agent.tools.worktrees import (
    WORKTREE_BIND_TASK_TOOL_NAME,
    WORKTREE_CREATE_TOOL_NAME,
    WORKTREE_TOOL_NAMES,
)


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
    dlubal_tool = _tool("search_dlubal_knowledge", "Search the Dlubal knowledge base")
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

    registry = build_tool_registry(
        web_tools=[web_tool],
        dlubal_tools=[dlubal_tool],
        mcp_tools=[mcp_read_tool, mcp_write_tool],
    )

    by_name = registry.descriptors_by_name()

    assert by_name[TODO_WRITE_TOOL_NAME].source == "builtin"
    assert by_name[TODO_WRITE_TOOL_NAME].group == "planning"
    assert by_name[TODO_WRITE_TOOL_NAME].risk_level == "read"
    assert by_name[TODO_WRITE_TOOL_NAME].read_only is True
    assert by_name[TODO_WRITE_TOOL_NAME].requires_confirmation is False
    assert by_name[TODO_WRITE_TOOL_NAME].enabled_by_default is True

    assert by_name[TASK_TOOL_NAME].source == "builtin"
    assert by_name[TASK_TOOL_NAME].group == "delegation"
    assert by_name[TASK_TOOL_NAME].risk_level == "read"
    assert by_name[TASK_TOOL_NAME].read_only is True
    assert by_name[TASK_TOOL_NAME].requires_confirmation is False
    assert by_name[TASK_TOOL_NAME].enabled_by_default is True

    assert by_name[LOAD_SKILL_TOOL_NAME].source == "builtin"
    assert by_name[LOAD_SKILL_TOOL_NAME].group == "knowledge"
    assert by_name[LOAD_SKILL_TOOL_NAME].risk_level == "read"
    assert by_name[LOAD_SKILL_TOOL_NAME].read_only is True
    assert by_name[LOAD_SKILL_TOOL_NAME].requires_confirmation is False
    assert by_name[LOAD_SKILL_TOOL_NAME].enabled_by_default is True

    assert by_name[COMPACT_TOOL_NAME].source == "builtin"
    assert by_name[COMPACT_TOOL_NAME].group == "context"
    assert by_name[COMPACT_TOOL_NAME].risk_level == "read"
    assert by_name[COMPACT_TOOL_NAME].read_only is True
    assert by_name[COMPACT_TOOL_NAME].requires_confirmation is False
    assert by_name[COMPACT_TOOL_NAME].enabled_by_default is True

    assert by_name["tavily_search"].source == "web"
    assert by_name["tavily_search"].group == "web_search"
    assert by_name["tavily_search"].requires_flag == "web_search_enabled"
    assert by_name["tavily_search"].read_only is True

    assert by_name["search_dlubal_knowledge"].source == "rag"
    assert by_name["search_dlubal_knowledge"].group == "dlubal_knowledge"
    assert by_name["search_dlubal_knowledge"].requires_flag == "dlubal_knowledge_enabled"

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
    registry = build_tool_registry(web_tools=[web_tool], mcp_tools=[mcp_tool])

    todo_tool = registry.descriptors_by_name()[TODO_WRITE_TOOL_NAME].tool
    load_skill_tool = registry.descriptors_by_name()[LOAD_SKILL_TOOL_NAME].tool
    compact_tool = registry.descriptors_by_name()[COMPACT_TOOL_NAME].tool
    task_system_tools = [
        registry.descriptors_by_name()[name].tool for name in TASK_SYSTEM_TOOL_NAMES
    ]
    worktree_tools = [
        registry.descriptors_by_name()[name].tool for name in WORKTREE_TOOL_NAMES
    ]
    task_tool = registry.descriptors_by_name()[TASK_TOOL_NAME].tool

    assert registry.select(
        state={"web_search_enabled": True, "mcp_enabled_servers": []},
        intent_tools=[],
    ) == [
        todo_tool,
        load_skill_tool,
        compact_tool,
        *task_system_tools,
        *worktree_tools,
        task_tool,
    ]

    assert registry.select(
        state={"web_search_enabled": True, "mcp_enabled_servers": ["docs"]},
        intent_tools=[web_tool],
    ) == [
        todo_tool,
        load_skill_tool,
        compact_tool,
        *task_system_tools,
        *worktree_tools,
        mcp_tool,
        web_tool,
        task_tool,
    ]


def test_tool_registry_from_tools_preserves_existing_capability_filter_shape():
    web_tool = _tool("tavily_search", "Search the web for current information")
    mcp_tool = _mcp_tool("mcp__docs__get_member", description="Read member data")

    registry = ToolRegistry.from_tools([web_tool, mcp_tool], web_tools=[web_tool])

    assert registry.select(
        state={"web_search_enabled": True, "mcp_enabled_servers": ["docs"]},
        intent_tools=[web_tool],
    ) == [web_tool, mcp_tool]


def test_tool_registry_from_tools_identifies_web_source_without_selecting_without_intent():
    web_tool = _tool("tavily_search", "Search the web for current information")

    registry = ToolRegistry.from_tools([web_tool])

    descriptor = registry.descriptors_by_name()["tavily_search"]
    assert descriptor.source == "web"
    assert registry.select(state={"web_search_enabled": True}, intent_tools=[]) == []


def test_tool_registry_has_no_permission_policy_compatibility_parameters():
    assert "permission_policy" not in inspect.signature(ToolRegistry).parameters
    assert "permission_policy" not in inspect.signature(build_tool_registry).parameters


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

    registry = build_tool_registry(mcp_tools=[mcp_tool])

    registered_tool = registry.descriptors_by_name()["mcp__design__create_member"].tool
    result = asyncio.run(registered_tool.ainvoke({"member_id": 11}))

    assert result == "created 11"
    assert calls == [11]
    descriptor = registry.descriptors_by_name()["mcp__design__create_member"]
    assert descriptor.requires_confirmation is True
    assert descriptor.tool is mcp_tool
    assert registered_tool is mcp_tool


def test_tool_registry_registers_team_tools_as_builtin_parent_agent_tools(tmp_path):
    manager = AgentTeamManager(AgentTeamStore(tmp_path / "team.sqlite"))

    registry = build_tool_registry(team_manager=manager)

    by_name = registry.descriptors_by_name()
    for team_tool_name in TEAM_TOOL_NAMES:
        assert by_name[team_tool_name].source == "builtin"
        assert by_name[team_tool_name].group == "team"
        assert by_name[team_tool_name].enabled_by_default is True

    assert by_name[TEAM_SPAWN_TEAMMATE_TOOL_NAME].source == "builtin"
    assert by_name[TEAM_SPAWN_TEAMMATE_TOOL_NAME].group == "team"
    assert by_name[TEAM_SPAWN_TEAMMATE_TOOL_NAME].read_only is False
    assert by_name[TEAM_SPAWN_TEAMMATE_TOOL_NAME].enabled_by_default is True
    assert by_name[TEAM_SEND_MESSAGE_TOOL_NAME].group == "team"
    assert by_name[TEAM_SEND_MESSAGE_TOOL_NAME].read_only is False
    assert by_name[TEAM_CHECK_INBOX_TOOL_NAME].group == "team"
    assert by_name[TEAM_CHECK_INBOX_TOOL_NAME].read_only is True

    selected_names = [
        tool.name
        for tool in registry.select(
            state={"web_search_enabled": False},
            intent_tools=[],
        )
    ]
    assert TEAM_SPAWN_TEAMMATE_TOOL_NAME in selected_names
    assert TEAM_SEND_MESSAGE_TOOL_NAME in selected_names
    assert TEAM_CHECK_INBOX_TOOL_NAME in selected_names


def test_tool_registry_registers_worktree_tools_as_high_risk_builtins(tmp_path):
    settings = type(
        "Settings",
        (),
        {
            "task_system_db_path": tmp_path / "tasks.sqlite",
            "skills_dir": tmp_path / "skills",
            "repo_root_path": tmp_path / "repo",
            "worktree_root_path": tmp_path / "worktrees",
        },
    )()

    registry = build_tool_registry(settings=settings)
    by_name = registry.descriptors_by_name()

    for tool_name in WORKTREE_TOOL_NAMES:
        assert by_name[tool_name].source == "builtin"
        assert by_name[tool_name].group == "worktree"
        assert by_name[tool_name].risk_level == "high"
        assert by_name[tool_name].read_only is False
        assert by_name[tool_name].enabled_by_default is True

    assert by_name[WORKTREE_CREATE_TOOL_NAME].requires_confirmation is False
    assert by_name[WORKTREE_BIND_TASK_TOOL_NAME].requires_confirmation is False
