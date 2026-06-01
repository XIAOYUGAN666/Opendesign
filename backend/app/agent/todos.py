from __future__ import annotations

from typing import Annotated, Any, Literal

from langchain_core.messages import ToolMessage
from langchain_core.tools import InjectedToolCallId, StructuredTool
from langgraph.types import Command
from pydantic import BaseModel, Field

TODO_WRITE_TOOL_NAME = "todo_write"
TodoStatus = Literal["pending", "in_progress", "completed"]


class TodoItemInput(BaseModel):
    content: str = Field(..., min_length=1)
    status: TodoStatus


class TodoWriteInput(BaseModel):
    todos: list[TodoItemInput]


def normalize_todos(todos: list[Any]) -> list[dict[str, str]]:
    normalized: list[dict[str, str]] = []
    for index, todo in enumerate(todos):
        if isinstance(todo, TodoItemInput):
            content = todo.content
            status = todo.status
        elif isinstance(todo, dict):
            content = str(todo.get("content") or "").strip()
            status = str(todo.get("status") or "")
        else:
            msg = f"todos[{index}] must be an object"
            raise ValueError(msg)

        if not content:
            msg = f"todos[{index}].content must not be empty"
            raise ValueError(msg)
        if status not in ("pending", "in_progress", "completed"):
            msg = f"todos[{index}].status must be pending, in_progress, or completed"
            raise ValueError(msg)
        normalized.append({"content": content, "status": status})
    return normalized


def todo_write(
    todos: list[TodoItemInput],
    tool_call_id: Annotated[str, InjectedToolCallId],
) -> Command:
    """Create or update the current thread's planning checklist."""

    normalized = normalize_todos(todos)
    return Command(
        update={
            "agent_todos": normalized,
            "todo_rounds_since_update": 0,
            "messages": [
                ToolMessage(
                    content=f"Updated {len(normalized)} tasks",
                    name=TODO_WRITE_TOOL_NAME,
                    tool_call_id=tool_call_id,
                )
            ],
        }
    )


def build_todo_write_tool():
    return StructuredTool.from_function(
        func=todo_write,
        name=TODO_WRITE_TOOL_NAME,
        description=(
            "Create and update a task list for the current thread. Use before "
            "multi-step implementation, debugging, refactoring, or investigation "
            "work, then update statuses as tasks move through pending, "
            "in_progress, and completed."
        ),
    )
