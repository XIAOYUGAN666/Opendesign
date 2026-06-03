from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Annotated

from langchain_core.messages import AIMessage, AnyMessage, ToolMessage
from langgraph.graph import START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from typing_extensions import TypedDict

from app.agent.runtime.task_system import AgentTaskStore
from app.agent.tools.registry import build_tool_registry
from app.agent.tools.task_system import (
    TASK_CLAIM_TOOL_NAME,
    TASK_COMPLETE_TOOL_NAME,
    TASK_CREATE_TOOL_NAME,
    TASK_GET_TOOL_NAME,
    TASK_LIST_TOOL_NAME,
    TASK_SYSTEM_TOOL_NAMES,
    build_task_system_tools,
)
from app.agent.tools.tasks import allowed_subtask_descriptors


class TaskSystemToolState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    agent_tasks: list[dict]


def _run_tool(
    store: AgentTaskStore,
    tool_name: str,
    args: dict,
) -> TaskSystemToolState:
    builder = StateGraph(TaskSystemToolState)
    builder.add_node("tools", ToolNode(build_task_system_tools(store)))
    builder.add_edge(START, "tools")
    graph = builder.compile()
    ai_message = AIMessage(
        content="",
        tool_calls=[
            {
                "name": tool_name,
                "args": args,
                "id": f"{tool_name}-call-1",
            }
        ],
    )
    return asyncio.run(
        graph.ainvoke(
            {"messages": [ai_message]},
            {"configurable": {"thread_id": "task-system-thread"}},
        )
    )


def test_task_create_tool_persists_task_and_updates_graph_snapshot(tmp_path: Path) -> None:
    store = AgentTaskStore(tmp_path / "tasks.sqlite")

    result = _run_tool(
        store,
        TASK_CREATE_TOOL_NAME,
        {
            "subject": "setup database schema",
            "description": "Create project tables.",
        },
    )

    stored = store.list_tasks()
    tool_message = result["messages"][-1]
    assert isinstance(tool_message, ToolMessage)
    assert tool_message.name == TASK_CREATE_TOOL_NAME
    assert "Created" in tool_message.content
    assert "setup database schema" in tool_message.content
    assert len(stored) == 1
    assert result["agent_tasks"] == [stored[0].to_dict()]


def test_task_claim_tool_reports_blocking_dependencies_without_claiming(
    tmp_path: Path,
) -> None:
    store = AgentTaskStore(tmp_path / "tasks.sqlite")
    schema = store.create_task(subject="setup schema")
    endpoints = store.create_task(
        subject="create API endpoints",
        blocked_by=[schema.id],
    )

    result = _run_tool(
        store,
        TASK_CLAIM_TOOL_NAME,
        {"task_id": endpoints.id, "owner": "agent-a"},
    )

    tool_message = result["messages"][-1]
    assert isinstance(tool_message, ToolMessage)
    assert tool_message.name == TASK_CLAIM_TOOL_NAME
    assert "Blocked by" in tool_message.content
    assert schema.id in tool_message.content
    assert store.get_task(endpoints.id).status == "pending"
    assert result["agent_tasks"][1]["status"] == "pending"


def test_task_complete_tool_reports_newly_unblocked_downstream_tasks(
    tmp_path: Path,
) -> None:
    store = AgentTaskStore(tmp_path / "tasks.sqlite")
    schema = store.create_task(subject="setup schema")
    endpoints = store.create_task(
        subject="create API endpoints",
        blocked_by=[schema.id],
    )
    store.claim_task(schema.id, owner="agent-a")

    result = _run_tool(
        store,
        TASK_COMPLETE_TOOL_NAME,
        {"task_id": schema.id},
    )

    tool_message = result["messages"][-1]
    assert isinstance(tool_message, ToolMessage)
    assert tool_message.name == TASK_COMPLETE_TOOL_NAME
    assert "Completed" in tool_message.content
    assert "Unblocked" in tool_message.content
    assert endpoints.id in tool_message.content
    assert store.get_task(schema.id).status == "completed"
    assert result["agent_tasks"][0]["status"] == "completed"
    assert result["agent_tasks"][1]["status"] == "pending"


def test_task_system_tools_register_with_policy_metadata_and_stay_out_of_subtasks(
    tmp_path: Path,
) -> None:
    settings = SimpleNamespace(
        task_system_db_path=tmp_path / "tasks.sqlite",
        skills_dir=tmp_path / "skills",
    )

    registry = build_tool_registry(settings=settings)
    by_name = registry.descriptors_by_name()

    assert set(TASK_SYSTEM_TOOL_NAMES).issubset(by_name)
    assert by_name[TASK_CREATE_TOOL_NAME].group == "task_system"
    assert by_name[TASK_CREATE_TOOL_NAME].read_only is False
    assert by_name[TASK_LIST_TOOL_NAME].read_only is True
    assert by_name[TASK_GET_TOOL_NAME].read_only is True
    assert by_name[TASK_CLAIM_TOOL_NAME].read_only is False
    assert by_name[TASK_COMPLETE_TOOL_NAME].read_only is False

    allowed = allowed_subtask_descriptors(
        registry.descriptors,
        state={},
        intent_tools=[],
    )

    assert set(TASK_SYSTEM_TOOL_NAMES).isdisjoint(
        {descriptor.name for descriptor in allowed}
    )
