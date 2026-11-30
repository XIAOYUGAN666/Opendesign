"""Main-agent tools for delegated roles with application-owned admission."""

from asyncio import create_task
from contextvars import Context
from typing import TYPE_CHECKING, Annotated, Literal
from uuid import UUID, uuid5

from langchain.tools import ToolRuntime, tool
from langchain_core.messages import ToolMessage
from pydantic import Field

from src.agent.subagents.collaboration.model import select_child_model

from .mentions import KNOWLEDGE_WAIT_SECONDS, selected_roles
from .service import SubagentService, child_client, graph_for_role
from .tasks import TaskRecord, TaskRepository, TaskTool

if TYPE_CHECKING:
    from deepagents.middleware.async_subagents import AsyncSubAgent

Description = Annotated[str, Field(min_length=1, max_length=10000)]
TaskName = Annotated[str, Field(min_length=1, max_length=120)]


async def _execute_child_action(store, action, *args, **kwargs):
    async def invoke():
        async with child_client() as client:
            service = SubagentService(TaskRepository(store), client)
            return await getattr(service, action)(*args, **kwargs)

    # The official loopback transport runs in-process. Isolate the parent
    # request principal before creating or reading an independently scoped child.
    return await create_task(invoke(), context=Context())


def create_plugin_task_tools(roles, catalog, effective):
    if effective is None:
        return []
    by_id = {role.id: role for role in roles}
    # The public AsyncSubAgent config supplies the transport/graph convention.
    # The SDK boundary below additionally binds the durable application authority.
    specs: dict[str, "AsyncSubAgent"] = {
        role.id: {
            "name": role.id, "description": role.definition.description,
            "graph_id": graph_for_role(role.id),
            "mode": "isolated" if role.id == "knowledge-researcher" else "fork",
            "notify_parent": False,
        }
        for role in roles
    }

    @tool
    async def start_async_task(
        role_id: str,
        task_name: TaskName,
        description: Description,
        runtime: ToolRuntime,
        mode: Literal["fork", "isolated"] | None = None,
        model: str | None = None,
        reasoning_effort: str | None = None,
    ) -> dict:
        """Start a background subagent on a new thread and return its task ID immediately."""
        role = by_id.get(role_id)
        if role is None or not runtime.tool_call_id:
            return {"status": "roleUnavailable"}
        role_spec = specs[role_id]
        try:
            selection = select_child_model(
                role.definition.model, role.definition.reasoning_effort,
                model, reasoning_effort, runtime.context,
            )
        except ValueError:
            return {"status": "modelUnavailable"}
        links = ()
        if role.definition.tools:
            active = await catalog.catalog_for_role(role)
            links = tuple(
                TaskTool(connector=entry.connector_instance_id, name=entry.native_tool_name, schema_digest=entry.schema_digest)
                for entry in role.tool_entries(active)
            )
            if not links:
                return {"status": "toolsUnavailable"}
        message, mentions = selected_roles(runtime.state.get("messages", []))
        if role_id in mentions and message is not None:
            reference = f"{message.id or effective.logical_run_id}:mentioned:{role_id}"
        else:
            reference = f"{effective.logical_run_id}:{runtime.tool_call_id}"
        task_id = uuid5(effective.thread_id, reference)
        task = TaskRecord(
            id=task_id, parent_thread_id=effective.thread_id,
            parent_run_id=effective.logical_run_id, workspace_id=effective.workspace_id,
            workspace_binding_version=effective.workspace_binding_version,
            role_id=role.id, role_name=role.definition.name, task_name=task_name,
            tool_call_id=runtime.tool_call_id,
            source_name=role.source_name,
            model=selection.model, reasoning_effort=selection.reasoning_effort,
            package_version=role.version, installation_id=role.installation_id,
            permission_profile=effective.permission_profile,
            permission_profile_revision=effective.permission_profile_revision,
            allowed_tools=links,
        )
        launched = await _execute_child_action(
            runtime.store, "start", task, runtime.state.get("messages", []),
            description, mode=mode or role_spec["mode"],
        )
        if launched is None:
            return {"status": "taskLimitReached", "limit": 4}
        return {
            "task_id": str(launched.id), "role": launched.role_name, "task_name": launched.task_name,
            "status": launched.status, "started_at": launched.started_at.isoformat(),
        }

    start_async_task.description += "\nAvailable roles:\n" + "\n".join(
        f"- {ref}: {spec['description']}" for ref, spec in specs.items()
    )

    @tool
    async def check_async_task(
        task_id: UUID, runtime: ToolRuntime,
        item_ids: Annotated[list[Annotated[str, Field(min_length=1, max_length=128)]] | None, Field(min_length=1, max_length=24)] = None,
        offset: Annotated[int | None, Field(ge=0, le=10_000)] = None,
    ) -> dict | ToolMessage:
        """Read a task's status or delivery. For a completed knowledge task, filter by item_ids or pass offset=0 to page its verified findings; follow next_offset with the same filter."""
        filters = {} if item_ids is None and offset is None else {"item_ids": item_ids, "offset": offset}
        result = await _execute_child_action(runtime.store, "check", effective.thread_id, task_id, **filters)
        return _task_result(result, runtime, "check_async_task")

    @tool
    async def wait_async_task(
        task_id: UUID, runtime: ToolRuntime,
        timeout_seconds: Annotated[float, Field(ge=0, le=KNOWLEDGE_WAIT_SECONDS)] = 15,
    ) -> dict | ToolMessage:
        """Wait for the specified background task for a bounded duration."""
        result = await _execute_child_action(
            runtime.store, "check", effective.thread_id, task_id, wait_seconds=timeout_seconds,
        )
        return _task_result(result, runtime, "wait_async_task")

    @tool
    async def list_async_tasks(runtime: ToolRuntime) -> list[dict]:
        """List child task IDs, fixed roles, task names and statuses in this conversation."""
        tasks = await _execute_child_action(runtime.store, "list_tasks", effective.thread_id)
        return [{
            "task_id": task["id"], "role": task["role"],
            "task_name": task["task_name"], "status": task["status"],
        } for task in tasks]

    @tool
    async def update_async_task(target: TaskName, instruction: Description, runtime: ToolRuntime) -> dict:
        """Send follow-up instructions to the exact task ID or its unique task name."""
        return await _execute_child_action(runtime.store, "update", effective.thread_id, target, instruction)

    @tool
    async def cancel_async_task(target: TaskName, runtime: ToolRuntime) -> dict:
        """Cancel the task with the given ID or unique task name in this conversation."""
        return await _execute_child_action(runtime.store, "cancel", effective.thread_id, target)

    controls = [list_async_tasks, check_async_task, wait_async_task, update_async_task, cancel_async_task]
    return [start_async_task, *controls] if roles else controls


def _task_result(result: dict, runtime: ToolRuntime, name: str):
    from src.agent.subagents.knowledge_researcher.schemas import KnowledgeDelivery

    delivery = result.get("knowledge_delivery")
    images = result.pop("images", [])
    if delivery and runtime.tool_call_id:
        packet = KnowledgeDelivery.model_validate(delivery)
        return ToolMessage(
            content=packet.model_dump_json(by_alias=True), tool_call_id=runtime.tool_call_id,
            name=name, response_metadata={"knowledgeAsyncTaskId": result["id"]},
        )
    if images and runtime.tool_call_id:
        import json

        return ToolMessage(
            content=[{"type": "text", "text": json.dumps(result, ensure_ascii=False)}, *images],
            tool_call_id=runtime.tool_call_id, name=name,
        )
    return result
