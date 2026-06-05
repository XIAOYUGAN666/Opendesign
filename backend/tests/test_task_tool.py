from __future__ import annotations

import asyncio
from typing import Annotated

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import StructuredTool
from langgraph.graph import START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from typing_extensions import TypedDict

from app.agent.runtime.team import AgentTeamManager, AgentTeamStore
from app.agent.tools.hooks import ToolHookRegistry
from app.agent.tools.registry import build_tool_registry
from app.agent.tools.skills import LOAD_SKILL_TOOL_NAME
from app.agent.tools.tasks import (
    TASK_TOOL_NAME,
    TaskExecutor,
    allowed_subtask_descriptors,
    build_task_tool,
)
from app.agent.tools.team import TEAM_TOOL_NAMES
from app.agent.tools.todos import TODO_WRITE_TOOL_NAME


class TaskToolState(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    web_search_enabled: bool
    dlubal_knowledge_enabled: bool
    mcp_enabled_servers: list[str]


def _tool(name: str, description: str = "tool", response: str = "ok"):
    calls: list[dict] = []

    def run(query: str = "", member_id: int = 0) -> str:
        calls.append({"query": query, "member_id": member_id})
        return response

    return (
        StructuredTool.from_function(func=run, name=name, description=description),
        calls,
    )


def _mcp_tool(name: str, *, server: str = "docs", read_only: bool = True):
    tool, calls = _tool(name, "Read MCP data" if read_only else "Create MCP data")
    tool.metadata = {
        "mcp_server": server,
        "mcp_tool_name": name.rsplit("__", 1)[-1],
        "readOnlyHint": read_only,
        "destructiveHint": not read_only,
    }
    return tool, calls


def test_allowed_subtask_descriptors_excludes_recursive_planning_and_high_risk_tools():
    web_tool, _ = _tool("tavily_search", "Search the web for current information")
    dlubal_tool, _ = _tool("search_dlubal_knowledge", "Search Dlubal knowledge")
    mcp_read_tool, _ = _mcp_tool("mcp__docs__get_member", read_only=True)
    mcp_write_tool, _ = _mcp_tool(
        "mcp__docs__create_member",
        read_only=False,
    )
    registry = build_tool_registry(
        web_tools=[web_tool],
        dlubal_tools=[dlubal_tool],
        mcp_tools=[mcp_read_tool, mcp_write_tool],
    )

    allowed = allowed_subtask_descriptors(
        registry.descriptors,
        state={
            "web_search_enabled": True,
            "dlubal_knowledge_enabled": True,
            "mcp_enabled_servers": ["docs"],
        },
        intent_tools=[web_tool],
    )
    allowed_names = [descriptor.name for descriptor in allowed]

    assert allowed_names == [
        "mcp__docs__get_member",
        "tavily_search",
        "search_dlubal_knowledge",
    ]
    assert TASK_TOOL_NAME not in allowed_names
    assert TODO_WRITE_TOOL_NAME not in allowed_names
    assert LOAD_SKILL_TOOL_NAME not in allowed_names
    assert "mcp__docs__create_member" not in allowed_names


def test_allowed_subtask_descriptors_excludes_team_tools(tmp_path):
    registry = build_tool_registry(
        team_manager=AgentTeamManager(AgentTeamStore(tmp_path / "team.sqlite"))
    )

    allowed = allowed_subtask_descriptors(
        registry.descriptors,
        state={},
        intent_tools=[],
    )
    allowed_names = [descriptor.name for descriptor in allowed]

    for team_tool_name in TEAM_TOOL_NAMES:
        assert team_tool_name not in allowed_names


def test_allowed_subtask_descriptors_respects_capability_flags_and_web_intent():
    web_tool, _ = _tool("tavily_search", "Search the web for current information")
    mcp_read_tool, _ = _mcp_tool("mcp__docs__get_member")
    registry = build_tool_registry(web_tools=[web_tool], mcp_tools=[mcp_read_tool])

    allowed = allowed_subtask_descriptors(
        registry.descriptors,
        state={"web_search_enabled": True, "mcp_enabled_servers": []},
        intent_tools=[],
    )

    assert [descriptor.name for descriptor in allowed] == []


def test_task_tool_returns_summary_without_leaking_child_messages_to_parent_state():
    search_tool, calls = _tool("tavily_search", "Search the web", "search result")

    class FakeSubtaskModel:
        def __init__(self) -> None:
            self.calls = 0

        async def ainvoke(self, messages):
            self.calls += 1
            if self.calls == 1:
                assert all(
                    "parent-only context" not in str(message.content)
                    for message in messages
                )
                assert any(
                    isinstance(message, HumanMessage) and message.content == "Search steel code"
                    for message in messages
                )
                return AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "tavily_search",
                            "args": {"query": "steel code"},
                            "id": "child-call-1",
                        }
                    ],
                )
            assert any(
                isinstance(message, ToolMessage) and message.content == "search result"
                for message in messages
            )
            return AIMessage(content="Child summary only.")

    executor = TaskExecutor(
        model=FakeSubtaskModel(),
        tool_descriptors=build_tool_registry(web_tools=[search_tool]).descriptors,
        max_turns=4,
    )
    task_tool = build_task_tool(executor)
    parent_tool_message = _run_task_tool(
        task_tool,
        {
            "messages": [HumanMessage(content="parent-only context")],
            "web_search_enabled": True,
        },
        "Search steel code",
    )

    assert parent_tool_message.content == "Child summary only."
    assert calls == [{"query": "steel code", "member_id": 0}]


def test_task_tool_runs_child_tools_through_hooks():
    search_tool, calls = _tool("tavily_search", "Search the web", "search result")
    hook_registry = ToolHookRegistry(
        build_tool_registry(web_tools=[search_tool]).descriptors_by_name()
    )
    seen: list[str] = []
    hook_registry.register_pre_tool_use(lambda context: seen.append(context.tool_name))

    class FakeSubtaskModel:
        def __init__(self) -> None:
            self.calls = 0

        async def ainvoke(self, messages):
            self.calls += 1
            if self.calls == 1:
                return AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "tavily_search",
                            "args": {"query": "wind load"},
                            "id": "child-call-1",
                        }
                    ],
                )
            return AIMessage(content="Hooked summary.")

    executor = TaskExecutor(
        model=FakeSubtaskModel(),
        tool_descriptors=build_tool_registry(web_tools=[search_tool]).descriptors,
        tool_hooks=hook_registry,
        max_turns=4,
    )

    parent_tool_message = _run_task_tool(
        build_task_tool(executor),
        {"messages": [], "web_search_enabled": True},
        "Search wind load",
    )

    assert parent_tool_message.content == "Hooked summary."
    assert seen == ["tavily_search"]
    assert calls == [{"query": "wind load", "member_id": 0}]


def test_task_tool_stops_after_turn_limit_with_readable_fallback():
    class LoopingSubtaskModel:
        async def ainvoke(self, messages):
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "tavily_search",
                        "args": {"query": "loop"},
                        "id": f"child-call-{len(messages)}",
                    }
                ],
            )

    search_tool, calls = _tool("tavily_search", "Search the web", "loop result")
    executor = TaskExecutor(
        model=LoopingSubtaskModel(),
        tool_descriptors=build_tool_registry(web_tools=[search_tool]).descriptors,
        max_turns=2,
    )

    parent_tool_message = _run_task_tool(
        build_task_tool(executor),
        {"messages": [], "web_search_enabled": True},
        "Search loop",
    )

    assert "Subtask stopped after 2 turns" in parent_tool_message.content
    assert calls == [
        {"query": "loop", "member_id": 0},
        {"query": "loop", "member_id": 0},
    ]


def _run_task_tool(tool, state: dict, description: str) -> ToolMessage:
    builder = StateGraph(TaskToolState)
    builder.add_node("tools", ToolNode([tool]))
    builder.add_edge(START, "tools")
    graph = builder.compile()
    ai_message = AIMessage(
        content="",
        tool_calls=[
            {
                "name": TASK_TOOL_NAME,
                "args": {"description": description},
                "id": "task-call-1",
            }
        ],
    )
    result = asyncio.run(
        graph.ainvoke(
            {**state, "messages": [*state.get("messages", []), ai_message]},
            {"configurable": {"thread_id": "task-thread"}},
        )
    )
    tool_message = result["messages"][-1]
    assert isinstance(tool_message, ToolMessage)
    assert tool_message.name == TASK_TOOL_NAME
    return tool_message
