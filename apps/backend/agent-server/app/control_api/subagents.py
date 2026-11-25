"""Parent-scoped WebView access to LangGraph child task state and decisions."""

from datetime import datetime
from types import SimpleNamespace
from typing import Literal
from uuid import UUID

import httpx
from pydantic import BaseModel, ConfigDict, Field
from langgraph.graph.message import add_messages
from starlette.routing import Route

from app.agent.approval_state import ApprovalStateClient, ApprovalStateError
from app.agent.params.middleware.approval.interrupts import ApprovalInterruptPayload, ApprovalInterruptResponse
from app.agent.params.subagents.knowledge_researcher.schemas import KnowledgeDelivery
from app.agent.plugin_runtime.subagents.service import SubagentService, child_client
from app.agent.plugin_runtime.subagents.tasks import TaskEvent, TaskRecord, TaskRepository, TaskStatus
from app.workspaces.api_client import get_runtime_binding, get_thread_metadata
from app.workspaces.thread_binding import parse_thread_binding

from .plugin_management.common import _authorized, _body, _runtime


class SubagentView(BaseModel):
    id: UUID
    runId: UUID | None
    roleId: str
    roleName: str
    sourceName: str | None
    taskName: str
    toolCallId: str | None
    model: str
    reasoningEffort: str | None
    status: TaskStatus
    startedAt: datetime
    finishedAt: datetime | None
    events: tuple[TaskEvent, ...]

    @classmethod
    def from_task(cls, task: TaskRecord):
        return cls(
            id=task.id, runId=task.run_id, roleId=task.role_id, roleName=task.role_name,
            sourceName=task.source_name, taskName=task.task_name, toolCallId=task.tool_call_id, model=task.model,
            reasoningEffort=task.reasoning_effort, status=task.status, startedAt=task.started_at,
            finishedAt=task.finished_at, events=task.events,
        )


class SubagentInterrupt(BaseModel):
    id: str
    payload: ApprovalInterruptPayload


class SubagentDetail(BaseModel):
    task: SubagentView
    messages: list[dict]
    interrupts: list[SubagentInterrupt]
    knowledgeDelivery: KnowledgeDelivery | None = None


class SubagentList(BaseModel):
    tasks: list[SubagentView]
    paused: bool


class RoleOption(BaseModel):
    id: str
    name: str
    description: str
    sourceName: str | None


class RoleOptions(BaseModel):
    roles: list[RoleOption]


class PauseSubagents(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["pause", "continue"]


class ResumeSubagentApproval(BaseModel):
    model_config = ConfigDict(extra="forbid")
    runId: UUID
    responses: dict[str, ApprovalInterruptResponse] = Field(min_length=1, max_length=16)


class _DeploymentStore:
    """Use the deployment's official Store API outside a graph Runtime."""

    def __init__(self, store):
        self.store = store

    async def aget(self, namespace, key):
        try:
            item = await self.store.get_item(namespace, key)
        except httpx.HTTPStatusError as error:
            if error.response.status_code == 404:
                return None
            raise
        return None if item is None else SimpleNamespace(value=item["value"])

    async def asearch(self, namespace, **kwargs):
        items = await self.store.search_items(namespace, **kwargs)
        return [SimpleNamespace(value=item["value"]) for item in items["items"]]

    async def aput(self, namespace, key, value):
        await self.store.put_item(namespace, key, value)

    async def adelete(self, namespace, key):
        await self.store.delete_item(namespace, key)


async def _parent(request):
    parent = request.path_params["threadId"]
    try:
        metadata = await get_thread_metadata(parent)
        binding = parse_thread_binding(metadata, allow_extra_keys=True)
        await get_runtime_binding(binding.workspace_id, binding.workspace_binding_version)
    except (RuntimeError, ValueError) as error:
        raise ValueError("subagentParentUnavailable") from error
    return parent, binding


def _belongs(task, binding):
    return task.workspace_id == binding.workspace_id and task.workspace_binding_version == binding.workspace_binding_version


async def list_subagents(request):
    parent, binding = await _parent(request)
    async with child_client() as client:
        repository = TaskRepository(_DeploymentStore(client.store))
        service = SubagentService(repository, client)
        async with repository.lock(parent):
            tasks = []
            for task in await repository.list(parent):
                if _belongs(task, binding):
                    tasks.append(SubagentView.from_task(await service.refresh(task)))
            paused = bool(await repository.pause_state(parent)) or any(task.status == "paused" for task in tasks)
    return SubagentList(tasks=tasks, paused=paused).model_dump(mode="json", by_alias=True)


async def show_subagent(request):
    parent, binding = await _parent(request)
    task_id = request.path_params["taskId"]
    async with child_client() as client:
        repository = TaskRepository(_DeploymentStore(client.store))
        async with repository.lock(parent):
            task = await repository.read(parent, task_id)
            if task is None or not _belongs(task, binding):
                return None
            task = await SubagentService(repository, client).refresh(task)
            state = await client.threads.get_state(str(task.id)) if task.run_id else {}
            values = state.get("values", {})
            messages = values.get("messages", [])
            delivery = None
            if task.role_id == "knowledge-researcher":
                if task.status == "running":
                    progress = await repository.read_progress(task)
                    if progress:
                        messages = [message.model_dump(mode="json") for message in add_messages(messages, progress)]
                elif task.status == "completed":
                    delivery = values.get("full_knowledge_delivery") or values.get("structured_response")
        if delivery and delivery.get("source_texts"):
            from app.agent.params.subagents.knowledge_researcher.client import KnowledgeSearchClient
            from app.agent.params.subagents.knowledge_researcher.dependencies import validated_context_id
            from app.agent.params.subagents.knowledge_researcher.schemas import EvidenceGap
            from app.agent.params.subagents.knowledge_researcher.scope import task_correlation_id

            packet = KnowledgeDelivery.model_validate(delivery)
            correlation = packet.correlation
            locators = tuple({locator.model_dump_json(): locator
                              for citation in packet.citations for locator in citation.locators}.values())
            verified = False
            if (packet.context_id and correlation and correlation.thread_id and correlation.task_tool_call_id
                    and correlation.thread_id.root == str(parent)
                    and correlation.task_tool_call_id.root == task_correlation_id(str(task.id)) and locators):
                from asyncio import gather

                authority = KnowledgeSearchClient()
                verified = all(await gather(*(
                    validated_context_id(authority, packet.context_id, correlation, locators[start:start + 256])
                    for start in range(0, len(locators), 256)
                )))
            if not verified:
                delivery = KnowledgeDelivery(
                    outcome="no_evidence", stop_reason="source_recheck_required",
                    gaps=(EvidenceGap(item_id="source", reason="source_changed", missing="完整原文的发布状态或访问范围当前无法确认。"),),
                )
        try:
            pending = ApprovalStateClient.parse_pending(task.id, state) if task.status == "waiting" else None
        except ApprovalStateError:
            raise ValueError("subagentStateUnavailable") from None
        interrupts = [SubagentInterrupt(id=item.interrupt_id, payload=item.payload) for item in pending.interrupts] if pending else []
        return SubagentDetail(
            task=SubagentView.from_task(task), messages=messages,
            interrupts=interrupts, knowledgeDelivery=delivery,
        ).model_dump(mode="json", by_alias=True)


async def control_subagents(request):
    parent, _ = await _parent(request)
    body = await _body(request, PauseSubagents)
    async with child_client() as client:
        service = SubagentService(TaskRepository(_DeploymentStore(client.store)), client)
        if body.action == "pause":
            await service.pause_all(parent)
        else:
            await service.continue_all(parent)
    return {"action": body.action}


async def approve_subagent(request):
    parent, binding = await _parent(request)
    task_id = request.path_params["taskId"]
    body = await _body(request, ResumeSubagentApproval)
    async with child_client() as client:
        repository = TaskRepository(_DeploymentStore(client.store))
        task = await repository.read(parent, task_id)
        if task is None or not _belongs(task, binding):
            return None
        result = await SubagentService(repository, client).approve(parent, task_id, body.runId, body.responses)
    return SubagentView.from_task(result).model_dump(mode="json")


async def list_role_options(request):
    from asyncio import to_thread

    from app.agent.params.subagents.knowledge_researcher.deployment import knowledge_role
    from app.agent.plugin_runtime.subagents.snapshot import capture_plugin_roles

    runtime = _runtime(request)
    admitted = SimpleNamespace(
        preferences=runtime.preferences.read().values,
        packages=await to_thread(runtime.installed.available_packages),
    )
    roles = (knowledge_role(), *await to_thread(capture_plugin_roles, runtime, admitted))
    return RoleOptions(roles=[
        RoleOption(id=role.id, name=role.definition.name, description=role.definition.description, sourceName=role.source_name)
        for role in roles
    ]).model_dump(mode="json")


BASE = "/threads/{threadId:uuid}/subagents"
routes = [
    Route("/subagent-roles", _authorized(list_role_options), methods=["GET"]),
    Route(BASE, _authorized(list_subagents), methods=["GET"]),
    Route(BASE + "/control", _authorized(control_subagents), methods=["POST"]),
    Route(BASE + "/{taskId:uuid}", _authorized(show_subagent), methods=["GET"]),
    Route(BASE + "/{taskId:uuid}/approval", _authorized(approve_subagent), methods=["POST"]),
]
