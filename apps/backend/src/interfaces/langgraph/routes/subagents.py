"""Parent-scoped WebView access to LangGraph child task state and decisions."""

from datetime import datetime
from types import SimpleNamespace
from typing import Literal
from uuid import UUID

import httpx
from pydantic import BaseModel, ConfigDict, Field
from langgraph.graph.message import add_messages
from starlette.routing import Route

from src.agent.approvals.state_client import ApprovalStateClient, ApprovalStateError
from src.agent.approvals.interrupts import ApprovalInterruptPayload, ApprovalInterruptResponse
from src.agent.subagents.knowledge_researcher.schemas import KnowledgeDelivery
from src.agent.subagents.collaboration.service import SubagentService, child_client
from src.agent.subagents.collaboration.tasks import TaskEvent, TaskRecord, TaskRepository, TaskStatus
from src.agent.workspace.api_client import get_runtime_binding, get_thread_metadata
from src.agent.workspace.thread_binding import parse_thread_binding

from .plugin_management.common import _authorized, _body, _runtime
from src.interfaces.langgraph.approval_resume import ApprovalResumeError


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
    logicalTurnId: UUID | None = Field(default_factory=lambda: None)
    agentPath: str | None = Field(default_factory=lambda: None)
    supersededInterruptIds: tuple[str, ...] = Field(default_factory=tuple)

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
    ui: list[dict] = Field(default_factory=list)
    knowledgeDelivery: KnowledgeDelivery | None = None


class SubagentList(BaseModel):
    tasks: list[SubagentView]
    paused: bool
    completionActivity: tuple[TaskEvent, ...] = Field(default_factory=tuple)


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


async def _collaboration_view(repo: TaskRepository, agent) -> SubagentView | None:
    authority = await repo.child_authority(agent)
    observed = await repo.latest_child_turn(agent)
    if observed is None or observed.run_id is None:
        return None
    status = {
        "reserved": "starting", "launching": "starting",
        "running": "running", "waiting": "waiting",
        "completed": "completed", "failed": "failed", "cancelled": "cancelled",
    }[observed.status]
    superseded = await repo.superseded_interrupts(agent)
    return SubagentView(
        id=agent.thread_id, runId=observed.run_id, logicalTurnId=observed.turn.logical_turn_id,
        agentPath=str(agent.path), roleId=authority.role_id, roleName=authority.role_name,
        sourceName=authority.source_name, taskName=authority.task_name, toolCallId=authority.tool_call_id,
        model=authority.model,
        reasoningEffort=SubagentService.launch_authority(authority, observed).reasoning_effort,
        status=status, startedAt=observed.started_at or authority.started_at, finishedAt=observed.finished_at,
        events=await repo.activity_for_agent(agent),
        supersededInterruptIds=superseded,
    )


async def _collaboration_detail(parent, binding, task_id, client, repository: TaskRepository) -> SubagentDetail | None:
    child = await repository.resolve_agent(parent, str(task_id))
    if child is None or child == parent or not parent.path.is_prefix_of(child.path):
        return None
    task = await _collaboration_view(repository, child)
    if task is None:
        return None
    authority = await repository.child_authority(child)
    if not _belongs(authority, binding):
        return None
    state = await client.threads.get_state(str(child.thread_id))
    pending = None
    if task.status == "waiting":
        pending = ApprovalStateClient.parse_pending(child.thread_id, state)
    interrupts = [SubagentInterrupt(id=item.interrupt_id, payload=item.payload) for item in pending.interrupts if item.interrupt_id not in task.supersededInterruptIds] if pending else []
    values = state.get("values", {})
    return SubagentDetail(
        task=task, messages=values.get("messages", []), interrupts=interrupts, ui=values.get("ui", []),
    )


async def list_subagents(request):
    parent, binding = await _parent(request)
    async with child_client() as client:
        repository = TaskRepository(_DeploymentStore(client.store))
        service = SubagentService(repository, client)
        coordination = TaskRepository.configured(client.store)
        async with repository.lock(parent):
            tasks = []
            for task in await repository.list(parent):
                if _belongs(task, binding):
                    tasks.append(SubagentView.from_task(await service.refresh(task)))
            paused = bool(await repository.pause_state(parent)) or any(task.status == "paused" for task in tasks)
        actor = await coordination.agent_for_thread(parent) if coordination is not None else None
        if actor is not None:
            for child in await coordination.children_for_parent(actor):
                if _belongs(await coordination.child_authority(child), binding):
                    view = await _collaboration_view(coordination, child)
                    if view is not None:
                        tasks.append(view)
        completion = await coordination.completion_activity(actor) if actor is not None else ()
    return SubagentList(tasks=tasks, paused=paused, completionActivity=completion).model_dump(mode="json", by_alias=True)


async def show_subagent(request):
    parent, binding = await _parent(request)
    task_id = request.path_params["taskId"]
    async with child_client() as client:
        coordination = TaskRepository.configured(client.store)
        actor = await coordination.agent_for_thread(parent) if coordination is not None else None
        if actor is not None:
            view = await _collaboration_detail(actor, binding, task_id, client, coordination)
            if view is not None:
                return view.model_dump(mode="json", by_alias=True)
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
            from src.agent.subagents.knowledge_researcher.client import KnowledgeSearchClient
            from src.agent.subagents.knowledge_researcher.dependencies import validated_context_id
            from src.agent.subagents.knowledge_researcher.schemas import EvidenceGap
            from src.agent.subagents.knowledge_researcher.scope import task_correlation_id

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


async def _approve_collaboration_child(client, repository, child, binding, body):
    service = SubagentService(repository, client)
    async with repository.lock(child.thread_id):
        authority = await repository.child_authority(child)
        if not _belongs(authority, binding):
            return None
        active = await repository.active_child_turn(child)
        stale = await repository.superseded_interrupts(child)
        if set(body.responses).intersection(stale):
            raise ValueError("approvalSuperseded")
        if active is None or active.run_id != body.runId:
            raise ValueError("approvalStale")
        state = await client.threads.get_state(str(child.thread_id))
        pause, snapshot = await service.observe_child_approval(child, active, state)
        if pause is None or snapshot is None:
            raise ValueError("approvalStale")
        if pause.state == "superseded":
            raise ValueError("approvalSuperseded")
        try:
            accepted = await service.resume_child_approval(
                child, active, pause, snapshot, responses=body.responses,
            )
        except ApprovalResumeError as error:
            raise ValueError({
                "APPROVAL_INTERRUPT_STALE": "approvalStale",
                "APPROVAL_RESPONSE_INVALID": "approvalResponseInvalid",
                "APPROVAL_RESPONSE_CONFLICT": "approvalConflict",
            }.get(error.category, "approvalUnavailable")) from None
        except ValueError:
            raise ValueError("approvalStale") from None
        if accepted is None:
            raise ValueError("approvalResumeUnconfirmed")
        view = await _collaboration_view(repository, child)
        return view.model_dump(mode="json", by_alias=True) if view is not None else None


async def approve_subagent(request):
    parent, binding = await _parent(request)
    task_id = request.path_params["taskId"]
    body = await _body(request, ResumeSubagentApproval)
    async with child_client() as client:
        coordination = TaskRepository.configured(client.store)
        actor = await coordination.agent_for_thread(parent) if coordination is not None else None
        if actor is not None:
            child = await coordination.resolve_agent(actor, str(task_id))
            if child is not None and child != actor and actor.path.is_prefix_of(child.path):
                return await _approve_collaboration_child(client, coordination, child, binding, body)
        repository = TaskRepository(_DeploymentStore(client.store))
        task = await repository.read(parent, task_id)
        if task is None or not _belongs(task, binding):
            return None
        result = await SubagentService(repository, client).approve(parent, task_id, body.runId, body.responses)
    return SubagentView.from_task(result).model_dump(mode="json")


async def list_role_options(request):
    from asyncio import to_thread

    from src.agent.graphs.knowledge_subagent import knowledge_role
    from src.agent.subagents.collaboration.snapshot import capture_plugin_roles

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
