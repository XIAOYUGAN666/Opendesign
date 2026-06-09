from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

from langchain_core.messages import ToolMessage
from langchain_core.tools import InjectedToolCallId, StructuredTool
from langgraph.types import Command

from app.agent.runtime.task_system import AgentTaskStore, TaskOperationResult

TASK_CREATE_TOOL_NAME = "task_create"
TASK_LIST_TOOL_NAME = "task_list"
TASK_GET_TOOL_NAME = "task_get"
TASK_CLAIM_TOOL_NAME = "task_claim"
TASK_COMPLETE_TOOL_NAME = "task_complete"
TASK_SYSTEM_TOOL_NAMES = (
    TASK_CREATE_TOOL_NAME,
    TASK_LIST_TOOL_NAME,
    TASK_GET_TOOL_NAME,
    TASK_CLAIM_TOOL_NAME,
    TASK_COMPLETE_TOOL_NAME,
)


def default_task_system_db_path(settings: object | None = None) -> Path:
    configured = getattr(settings, "task_system_db_path", None)
    if configured is not None:
        return Path(configured)
    admin_db_path = getattr(settings, "admin_db_path", None)
    if admin_db_path is not None:
        return Path(admin_db_path).with_name("opendesign-tasks.sqlite")
    return Path(".langgraph_api") / "opendesign-tasks.sqlite"


def _snapshot(store: AgentTaskStore) -> list[dict]:
    return [task.to_dict() for task in store.list_tasks()]


def _tool_command(
    *,
    store: AgentTaskStore,
    tool_name: str,
    tool_call_id: str,
    content: str,
) -> Command:
    return Command(
        update={
            "agent_tasks": _snapshot(store),
            "messages": [
                ToolMessage(
                    content=content,
                    name=tool_name,
                    tool_call_id=tool_call_id,
                )
            ],
        }
    )


def _result_content(result: TaskOperationResult) -> str:
    if result.ok:
        content = result.message
        if result.unblocked_task_ids:
            content = f"{content}\nUnblocked: {', '.join(result.unblocked_task_ids)}"
        return content
    return result.message or result.status


def build_task_system_tools(store: AgentTaskStore) -> list[StructuredTool]:
    def task_create(
        subject: str,
        tool_call_id: Annotated[str, InjectedToolCallId],
        description: str = "",
        blocked_by: list[str] | None = None,
    ) -> Command:
        """Create a persistent task with optional blocked_by dependencies."""

        task = store.create_task(
            subject=subject,
            description=description,
            blocked_by=blocked_by,
        )
        return _tool_command(
            store=store,
            tool_name=TASK_CREATE_TOOL_NAME,
            tool_call_id=tool_call_id,
            content=f"Created {task.id}: {task.subject}",
        )

    def task_list(
        tool_call_id: Annotated[str, InjectedToolCallId],
    ) -> Command:
        """List persistent tasks with status, owner, and dependencies."""

        tasks = store.list_tasks()
        if not tasks:
            content = "No persistent tasks. Use task_create to add one."
        else:
            lines = []
            for task in tasks:
                blocked_by = (
                    f" blocked_by={','.join(task.blocked_by)}"
                    if task.blocked_by
                    else ""
                )
                owner = f" owner={task.owner}" if task.owner else ""
                lines.append(
                    f"{task.id}: {task.subject} [{task.status}]{owner}{blocked_by}"
                )
            content = "\n".join(lines)
        return _tool_command(
            store=store,
            tool_name=TASK_LIST_TOOL_NAME,
            tool_call_id=tool_call_id,
            content=content,
        )

    def task_get(
        task_id: str,
        tool_call_id: Annotated[str, InjectedToolCallId],
    ) -> Command:
        """Get full details for a persistent task by ID."""

        try:
            content = json.dumps(
                store.get_task(task_id).to_dict(),
                ensure_ascii=False,
                indent=2,
            )
        except KeyError:
            content = f"Task not found: {task_id}"
        return _tool_command(
            store=store,
            tool_name=TASK_GET_TOOL_NAME,
            tool_call_id=tool_call_id,
            content=content,
        )

    def task_claim(
        task_id: str,
        tool_call_id: Annotated[str, InjectedToolCallId],
        owner: str = "agent",
    ) -> Command:
        """Claim an unblocked pending persistent task for an owner."""

        result = store.claim_task(task_id, owner=owner)
        return _tool_command(
            store=store,
            tool_name=TASK_CLAIM_TOOL_NAME,
            tool_call_id=tool_call_id,
            content=_result_content(result),
        )

    def task_complete(
        task_id: str,
        tool_call_id: Annotated[str, InjectedToolCallId],
    ) -> Command:
        """Complete an in-progress persistent task and report newly unblocked tasks."""

        result = store.complete_task(task_id)
        return _tool_command(
            store=store,
            tool_name=TASK_COMPLETE_TOOL_NAME,
            tool_call_id=tool_call_id,
            content=_result_content(result),
        )

    return [
        StructuredTool.from_function(
            func=task_create,
            name=TASK_CREATE_TOOL_NAME,
            description=(
                "Create a persistent task with subject, description, and optional "
                "blocked_by dependency task IDs."
            ),
        ),
        StructuredTool.from_function(
            func=task_list,
            name=TASK_LIST_TOOL_NAME,
            description="List persistent tasks with status, owner, and dependencies.",
        ),
        StructuredTool.from_function(
            func=task_get,
            name=TASK_GET_TOOL_NAME,
            description="Get full details for one persistent task by ID.",
        ),
        StructuredTool.from_function(
            func=task_claim,
            name=TASK_CLAIM_TOOL_NAME,
            description=(
                "Claim a pending persistent task. The task can only be claimed when "
                "all blocked_by dependencies are completed."
            ),
        ),
        StructuredTool.from_function(
            func=task_complete,
            name=TASK_COMPLETE_TOOL_NAME,
            description=(
                "Mark an in-progress persistent task completed and report newly "
                "unblocked downstream tasks."
            ),
        ),
    ]
