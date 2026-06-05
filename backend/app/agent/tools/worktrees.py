from __future__ import annotations

from pathlib import Path
from typing import Annotated

from langchain_core.messages import ToolMessage
from langchain_core.tools import InjectedToolCallId, StructuredTool
from langgraph.types import Command

from app.agent.runtime.task_system import AgentTaskStore
from app.agent.runtime.worktrees import WorktreeManager, WorktreeOperationResult

WORKTREE_CREATE_TOOL_NAME = "worktree_create"
WORKTREE_BIND_TASK_TOOL_NAME = "worktree_bind_task"
WORKTREE_TOOL_NAMES = (
    WORKTREE_CREATE_TOOL_NAME,
    WORKTREE_BIND_TASK_TOOL_NAME,
)


def default_repo_root_path(settings: object | None = None) -> Path:
    configured = getattr(settings, "repo_root_path", None)
    if configured is not None:
        return Path(configured)
    return Path(__file__).resolve().parents[4]


def default_worktree_root_path(settings: object | None = None) -> Path:
    configured = getattr(settings, "worktree_root_path", None)
    if configured is not None:
        return Path(configured)
    return default_repo_root_path(settings) / ".langgraph_api" / "worktrees"


def _snapshot(store: AgentTaskStore) -> list[dict]:
    return [task.to_dict() for task in store.list_tasks()]


def _tool_command(
    *,
    manager: WorktreeManager,
    tool_name: str,
    tool_call_id: str,
    content: str,
) -> Command:
    return Command(
        update={
            "agent_tasks": _snapshot(manager.task_store),
            "messages": [
                ToolMessage(
                    content=content,
                    name=tool_name,
                    tool_call_id=tool_call_id,
                )
            ],
        }
    )


def _content(result: WorktreeOperationResult) -> str:
    return result.message or result.status


def build_worktree_tools(manager: WorktreeManager) -> list[StructuredTool]:
    def worktree_create(
        name: str,
        tool_call_id: Annotated[str, InjectedToolCallId],
        task_id: str = "",
    ) -> Command:
        """Create an isolated git worktree and optionally bind it to a task."""

        result = manager.create_worktree(name, task_id=task_id)
        return _tool_command(
            manager=manager,
            tool_name=WORKTREE_CREATE_TOOL_NAME,
            tool_call_id=tool_call_id,
            content=_content(result),
        )

    def worktree_bind_task(
        task_id: str,
        name: str,
        tool_call_id: Annotated[str, InjectedToolCallId],
    ) -> Command:
        """Bind an existing task to an existing managed worktree."""

        result = manager.bind_task_to_worktree(task_id, name)
        return _tool_command(
            manager=manager,
            tool_name=WORKTREE_BIND_TASK_TOOL_NAME,
            tool_call_id=tool_call_id,
            content=_content(result),
        )

    return [
        StructuredTool.from_function(
            func=worktree_create,
            name=WORKTREE_CREATE_TOOL_NAME,
            description=(
                "Create a git worktree under the managed worktree root and optionally "
                "bind it to a persistent task."
            ),
        ),
        StructuredTool.from_function(
            func=worktree_bind_task,
            name=WORKTREE_BIND_TASK_TOOL_NAME,
            description="Bind a persistent task to an existing managed worktree.",
        ),
    ]
