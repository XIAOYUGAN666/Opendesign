from __future__ import annotations

import asyncio
from typing import Annotated

from langchain_core.messages import AIMessage, AnyMessage, ToolMessage
from langgraph.graph import START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from typing_extensions import TypedDict

from app.agent.tools.todos import TODO_WRITE_TOOL_NAME, build_todo_write_tool


class TodoToolState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    agent_todos: list[dict]
    todo_rounds_since_update: int


def _run_todo_tool(todos: list[dict]) -> TodoToolState:
    builder = StateGraph(TodoToolState)
    builder.add_node("tools", ToolNode([build_todo_write_tool()]))
    builder.add_edge(START, "tools")
    graph = builder.compile()
    ai_message = AIMessage(
        content="",
        tool_calls=[
            {
                "name": TODO_WRITE_TOOL_NAME,
                "args": {"todos": todos},
                "id": "todo-call-1",
            }
        ],
    )
    return asyncio.run(
        graph.ainvoke(
            {"messages": [ai_message], "todo_rounds_since_update": 3},
            {"configurable": {"thread_id": "todo-thread"}},
        )
    )


def test_todo_write_updates_graph_state_and_resets_reminder_counter():
    result = _run_todo_tool(
        [
            {"content": "Read current implementation", "status": "completed"},
            {"content": "Add tests", "status": "in_progress"},
            {"content": "Implement todo state", "status": "pending"},
        ]
    )

    assert result["agent_todos"] == [
        {"content": "Read current implementation", "status": "completed"},
        {"content": "Add tests", "status": "in_progress"},
        {"content": "Implement todo state", "status": "pending"},
    ]
    assert result["todo_rounds_since_update"] == 0
    tool_message = result["messages"][-1]
    assert isinstance(tool_message, ToolMessage)
    assert tool_message.name == TODO_WRITE_TOOL_NAME
    assert tool_message.tool_call_id == "todo-call-1"
    assert tool_message.content == "Updated 3 tasks"


def test_todo_write_rejects_invalid_status_without_state_update():
    result = _run_todo_tool(
        [{"content": "This should not persist", "status": "blocked"}]
    )

    assert "agent_todos" not in result
    assert result["todo_rounds_since_update"] == 3
    tool_message = result["messages"][-1]
    assert isinstance(tool_message, ToolMessage)
    assert tool_message.name == TODO_WRITE_TOOL_NAME
    assert tool_message.status == "error"
