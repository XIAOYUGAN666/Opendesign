"""Same-deployment AsyncSubAgent launch over public Threads and Runs APIs."""

import asyncio
from contextlib import asynccontextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

import httpx
from langchain_core.messages import HumanMessage
from langgraph_sdk import get_client

from .tasks import MAX_OPEN_TASKS, OPEN_TASK_STATUSES, SERVER_LIFETIME, TaskRecord, TaskRepository, delegated_messages

PLUGIN_SUBAGENT_GRAPH = "plugin_subagent"
KNOWLEDGE_SUBAGENT_GRAPH = "knowledge_subagent"
_CHILD_LOOPBACK = ContextVar("child_loopback", default=False)


def is_child_loopback(scope) -> bool:
    # This root path is set by the official SDK's in-process transport,
    # not by an HTTP header or request body.
    return scope.get("root_path") == "/noauth" and _CHILD_LOOPBACK.get()


@asynccontextmanager
async def child_client():
    marker = _CHILD_LOOPBACK.set(True)
    try:
        async with get_client(api_key=None, timeout=15) as client:
            yield client
    finally:
        _CHILD_LOOPBACK.reset(marker)


def graph_for_role(role_id: str) -> str:
    return KNOWLEDGE_SUBAGENT_GRAPH if role_id == "knowledge-researcher" else PLUGIN_SUBAGENT_GRAPH


class SubagentService:
    def __init__(self, repository: TaskRepository, client):
        self.repository = repository
        self.client = client

    async def refresh(self, task: TaskRecord) -> TaskRecord:
        if task.status == "starting":
            return await self._recover_start(task)
        if task.status not in OPEN_TASK_STATUSES or task.run_id is None or task.status == "paused":
            return task
        run = await self.client.runs.get(str(task.id), str(task.run_id))
        phase = run["status"]
        if phase in {"pending", "running"} and task.server_lifetime == SERVER_LIFETIME:
            return task
        state = await self.client.threads.get_state(str(task.id))
        interrupted = any(item.get("interrupts") for item in state.get("tasks", ()))
        if task.server_lifetime != SERVER_LIFETIME and (interrupted or phase in {"pending", "running", "interrupted", "error"}):
            status = "paused"
        elif interrupted:
            status = "waiting"
        else:
            status = {"success": "completed", "interrupted": "cancelled"}.get(phase, "failed")
        if task.status == status:
            return task
        finished = None if status in OPEN_TASK_STATUSES else datetime.now(UTC)
        summary = None
        if status == "completed" and task.role_id == "knowledge-researcher":
            values = state.get("values", {})
            delivery = values.get("full_knowledge_delivery") or values.get("structured_response")
            if isinstance(delivery, dict) and delivery.get("kind") == "knowledge_delivery":
                summary = f"{len(delivery.get('items') or ())} 项核验结论，{len(delivery.get('gaps') or ())} 项待核实"
        updated = task.record(status, summary, status=status, finished_at=finished)
        await self.repository.save(updated)
        if task.role_id == "knowledge-researcher" and finished is not None:
            await self.repository.clear_progress(task)
        if status == "completed" and task.followups:
            return await self._create_followup(
                updated, messages=[{"role": "user", "content": text} for text in task.followups],
            )
        if status not in OPEN_TASK_STATUSES:
            await self._release_scope(task)
        return updated

    @staticmethod
    async def _release_scope(task):
        from src.agent.plugins.run_scope import get_plugin_runtime_composition, release_logical_scope

        composition = get_plugin_runtime_composition()
        scope = next((scope for scope in composition.logical_scopes.values() if scope.thread_id == task.id), None)
        if scope is not None:
            await release_logical_scope(scope.reference, task.id)

    async def resolve_target(self, parent: UUID, target: str) -> TaskRecord | None:
        # UUID addresses history even when the task is no longer in the active set.
        try:
            return await self.repository.read(parent, UUID(target))
        except ValueError:
            candidates = await self.repository.list(parent)
            matches = [task for task in candidates if task.task_name.casefold() == target.casefold()]
            return matches[0] if len(matches) == 1 else None

    async def _create_followup(self, task: TaskRecord, *, messages=(), instruction=None, command=None, checkpoint_id=None) -> TaskRecord:
        inputs = [{**message, "id": str(uuid4())} for message in messages]
        dispatch = task.model_copy(update={
            "dispatch_id": uuid4(), "server_lifetime": SERVER_LIFETIME, "status": "starting",
        })
        await self.repository.save(dispatch)
        try:
            run = await self.client.runs.create(
                str(task.id), graph_for_role(task.role_id), multitask_strategy="reject",
                input={"messages": inputs} if inputs else None,
                command=command, context=self.run_context(dispatch),
                checkpoint_id=checkpoint_id, durability="sync",
                metadata={"subagent_dispatch": str(dispatch.dispatch_id)},
            )
        except httpx.HTTPStatusError:
            await self.repository.save(task)
            raise
        run_id = UUID(run["run_id"])
        running = dispatch.record(
            "continued" if task.status in {"paused", "waiting"} else "updated",
            instruction,
            message_id=inputs[-1]["id"] if inputs else None, event_run_id=run_id,
            status="running", run_id=run_id,
            followups=task.followups if command else (), finished_at=None,
        )
        await self.repository.save(running)
        return running

    async def update(self, parent: UUID, target: str, instruction: str):
        async with self.repository.lock(parent):
            task = await self.resolve_target(parent, target)
            if task is None:
                return {"status": "taskTargetUnclear"}
            task = await self.refresh(task)
            if task.status in {"waiting", "running", "starting", "paused"}:
                if len(task.followups) >= 16:
                    return {"status": "taskQueueFull"}
                queued = task.record("queued", instruction, followups=(*task.followups, instruction))
                await self.repository.save(queued)
                return {"status": "queued", "task_id": str(task.id)}
            if task.status == "cancelled" or len(await self.repository.list(parent, open_only=True)) >= MAX_OPEN_TASKS:
                return {"status": "taskUnavailable"}
            launched = await self._create_followup(task, messages=[{"role": "user", "content": instruction}], instruction=instruction)
            return {"status": launched.status, "task_id": str(task.id)}

    async def cancel(self, parent: UUID, target: str):
        async with self.repository.lock(parent):
            task = await self.resolve_target(parent, target)
            if task is None:
                return {"status": "taskTargetUnclear"}
            task = await self.refresh(task)
            if task.status not in OPEN_TASK_STATUSES:
                return {"status": task.status, "task_id": str(task.id)}
            if task.run_id and task.status in {"starting", "running"}:
                await self.client.runs.cancel(str(task.id), str(task.run_id), wait=True, action="interrupt")
            cancelled = task.record("cancelled", status="cancelled", finished_at=datetime.now(UTC), followups=())
            await self.repository.save(cancelled)
            if task.role_id == "knowledge-researcher":
                await self.repository.clear_progress(task)
            await self._release_scope(cancelled)
            return {"status": "cancelled", "task_id": str(task.id)}

    async def pause_all(self, parent: UUID) -> None:
        async with self.repository.lock(parent):
            if not (await self.repository.pause_state(parent) or {}).get("paused"):
                await self.repository.set_pause_state(parent, {"paused": True})
            for phase in ("pending", "running"):
                runs = await self.client.runs.list(str(parent), status=phase, limit=1)
                if not runs:
                    continue
                run = runs[0]
                await self.client.runs.cancel(str(parent), run["run_id"], wait=True, action="interrupt")
                await self._record_parent_pause(parent, run)
                break
            for task in await self.repository.list(parent, open_only=True):
                current = await self.refresh(task)
                if current.status not in {"running", "starting"}:
                    continue
                if current.run_id:
                    await self.client.runs.cancel(str(task.id), str(current.run_id), wait=True, action="interrupt")
                    transport = await self.client.runs.get(str(task.id), str(current.run_id))
                    if transport["status"] == "success":
                        await self.refresh(current)
                        continue
                    state = await self.client.threads.get_state(str(task.id))
                    if any(item.get("interrupts") for item in state.get("tasks", ())):
                        await self.refresh(current)
                        continue
                await self.repository.save(current.record("paused", status="paused"))

    async def continue_all(self, parent: UUID) -> None:
        async with self.repository.lock(parent):
            await self._continue_parent(parent)
            for task in await self.repository.list(parent, open_only=True):
                current = await self.refresh(task)
                if current.status != "paused":
                    continue
                state = await self.client.threads.get_state(str(current.id))
                if any(item.get("interrupts") for item in state.get("tasks", ())):
                    await self.repository.save(current.record("waiting", status="waiting", server_lifetime=SERVER_LIFETIME))
                    continue
                if "tools" in state.get("next", ()):
                    # An interrupted write may already have reached Rhino. Only
                    # proceed from a confirmed boundary that cannot replay it.
                    continue
                checkpoint = (state.get("checkpoint") or {}).get("checkpoint_id")
                if checkpoint and state.get("next"):
                    await self._create_followup(current, checkpoint_id=checkpoint)
            still_paused = any(task.status == "paused" for task in await self.repository.list(parent, open_only=True))
            if not still_paused:
                await self.repository.set_pause_state(parent, {"paused": False})

    async def _record_parent_pause(self, parent, run):
        from src.agent.plugins.run_scope import PLUGIN_SCOPE_KEY, resolve_logical_scope
        from src.agent.plugins.errors import PluginRuntimeError

        state = await self.client.threads.get_state(str(parent))
        checkpoint = (state.get("checkpoint") or {}).get("checkpoint_id")
        if not checkpoint or not state.get("next"):
            return
        reference = run.get("metadata", {}).get(PLUGIN_SCOPE_KEY)
        try:
            scope = resolve_logical_scope(reference, parent)
        except PluginRuntimeError:
            return
        if scope.runtime_context is not None:
            await self.repository.set_pause_state(parent, {
                "paused": True, "checkpoint": checkpoint, "run_id": run["run_id"],
                "context": scope.runtime_context.model_dump(mode="json"),
            })

    async def _continue_parent(self, parent):
        from src.agent.runtime.run_config import normalize_run_config
        from src.interfaces.langgraph.auth import _admit_plugin_scope

        paused = await self.repository.pause_state(parent)
        if not paused or not paused.get("checkpoint"):
            return
        state = await self.client.threads.get_state(str(parent))
        checkpoint = (state.get("checkpoint") or {}).get("checkpoint_id")
        if checkpoint != paused["checkpoint"]:
            return
        if any(item.get("interrupts") for item in state.get("tasks", ())):
            return
        if "tools" in state.get("next", ()):
            raise ValueError("parentCheckpointUnconfirmed")
        admission = {"metadata": {}}
        envelope = {"context": paused["context"], "config": normalize_run_config(None)}
        await _admit_plugin_scope(parent, envelope, admission)
        # Runs.create rejects simultaneous context and configurable fields.
        # Its configurable compatibility path copies the saved context into the run.
        config = envelope["config"]
        config["configurable"] = {**envelope["context"], **config["configurable"]}
        await self.client.runs.create(
            str(parent), "agent", checkpoint_id=checkpoint, multitask_strategy="reject",
            input=None, durability="sync", config=config,
            metadata=admission["metadata"],
        )
        await self.repository.set_pause_state(parent, {"paused": True})

    async def approve(self, parent: UUID, task_id: UUID, run_id: UUID, responses):
        from src.agent.approvals.state_client import ApprovalStateClient
        from src.interfaces.langgraph.approval_resume import ApprovalResumeError, get_approval_resume_coordinator

        async def read_pending(thread):
            state = await self.client.threads.get_state(str(thread))
            return ApprovalStateClient.parse_pending(thread, state)

        async with self.repository.lock(parent):
            task = await self.repository.read(parent, task_id)
            if task is None or task.run_id != run_id or (task := await self.refresh(task)).status != "waiting":
                raise ValueError("APPROVAL_INTERRUPT_STALE")
            coordinator = get_approval_resume_coordinator()
            try:
                claim = await coordinator.validate_and_claim(task.id, responses, pending_reader=read_pending)
            except ApprovalResumeError as error:
                raise ValueError(error.category) from error
            if claim.snapshot.effective_run_context.workspace_id != task.workspace_id:
                await coordinator.release_rejected(claim)
                raise ValueError("APPROVAL_RESPONSE_INVALID")
            try:
                await self._restore_approval_scope(task, claim.snapshot)
                running = await self._create_followup(
                    task, checkpoint_id=claim.snapshot.checkpoint_id,
                    command={
                        "resume": {identity: decision.official_response() for identity, decision in claim.responses.items()},
                        "update": {"thread_approval_grants": list(claim.grants)},
                    },
                )
            except (httpx.HTTPStatusError, ValueError, PermissionError):
                await coordinator.release_rejected(claim)
                raise
            await coordinator.bind_accepted_resume(claim, f"/threads/{task.id}/runs/{running.run_id}")
            return running

    @staticmethod
    async def _restore_approval_scope(task, snapshot):
        from src.agent.plugins.run_scope import capture_logical_scope
        from src.agent.graphs.plugin_subagent import _role_for_task
        from src.agent.plugins.errors import PluginRuntimeError

        effective = snapshot.effective_run_context
        if (
            effective.thread_id != task.id
            or effective.logical_run_id != task.id
            or effective.permission_profile_revision != task.permission_profile_revision
            or effective.workspace_binding_version != task.workspace_binding_version
            or effective.plugin_scope_ref is None
        ):
            raise ValueError("APPROVAL_RESPONSE_INVALID")
        try:
            _role_for_task(task)
            limits = {(tool.connector, tool.name): tool.schema_digest for tool in task.allowed_tools}
            await capture_logical_scope(
                task.id, task.id, tool_limit=limits, restored_reference=effective.plugin_scope_ref,
                plugin_references=(task.role_id.split(":", 1)[0],), approval_snapshot=snapshot,
            )
        except (PermissionError, PluginRuntimeError):
            raise ValueError("APPROVAL_STATE_UNAVAILABLE") from None

    async def start(self, task: TaskRecord, history, description: str, *, mode: Literal["fork", "isolated"]):
        async with self.repository.lock(task.parent_thread_id):
            if await self.repository.pause_state(task.parent_thread_id):
                raise ValueError("subagentSessionPaused")
            prior = await self.repository.read(task.parent_thread_id, task.id)
            if prior is not None:
                return await self._recover_start(prior)
            for open_task in await self.repository.list(task.parent_thread_id, open_only=True):
                if open_task.status == "starting":
                    await self._recover_start(open_task)
                else:
                    await self.refresh(open_task)
            if len(await self.repository.list(task.parent_thread_id, open_only=True)) >= MAX_OPEN_TASKS:
                return None
            message_id = str(uuid4())
            messages = delegated_messages(history, description, mode=mode)
            messages[-1]["id"] = message_id
            graph_id = graph_for_role(task.role_id)
            if graph_id == KNOWLEDGE_SUBAGENT_GRAPH:
                original = next((message.text for message in reversed(history) if isinstance(message, HumanMessage)), "")
                if original.strip():
                    messages[-1]["additional_kwargs"] = {"knowledge_user_request": original}
            task = task.record("started", description, message_id=message_id, dispatch_id=uuid4())
            await self.repository.save(task)
            try:
                await self.client.threads.create(
                    thread_id=str(task.id), graph_id=graph_id,
                    metadata={
                        "parent_thread_id": str(task.parent_thread_id),
                        "workspace_id": str(task.workspace_id),
                        "subagent_name": task.role_name,
                    },
                )
                run = await self.client.runs.create(
                    str(task.id), graph_id, multitask_strategy="reject",
                    input={"messages": messages},
                    context=self.run_context(task),
                    metadata={"subagent_dispatch": str(task.dispatch_id)},
                    durability="sync",
                )
            except (httpx.HTTPError, TimeoutError):
                # A lost dispatch response can mean the server already accepted the run.
                return await self._recover_start(task)
            running = task.accept_run(UUID(run["run_id"]))
            await self.repository.save(running)
            return running

    @staticmethod
    def run_context(task: TaskRecord) -> dict:
        return {
            "parent_thread_id": str(task.parent_thread_id), "dispatch_id": str(task.dispatch_id),
            "model": task.model, "reasoning_effort": task.reasoning_effort,
        }

    async def _recover_start(self, task: TaskRecord) -> TaskRecord:
        if task.status != "starting":
            return task
        try:
            runs = await self.client.runs.list(str(task.id), limit=1)
        except httpx.HTTPStatusError as error:
            if error.response.status_code != 404:
                raise
            runs = []
        if not runs or runs[0].get("metadata", {}).get("subagent_dispatch") != str(task.dispatch_id):
            failed = task.record("failed", status="failed", finished_at=datetime.now(UTC))
            await self.repository.save(failed)
            return failed
        active = task.accept_run(UUID(runs[0]["run_id"]))
        await self.repository.save(active)
        return await self.refresh(active)

    async def check(self, parent: UUID, task_id: UUID, *, wait_seconds: float = 0,
                    item_ids: list[str] | None = None, offset: int | None = None):
        stop = asyncio.get_running_loop().time() + wait_seconds
        joined_run = None
        while True:
            async with self.repository.lock(parent):
                item = await self.repository.read(parent, task_id)
                if item is None:
                    return {"status": "taskNotFound"}
                task = await self._recover_start(item) if item.status == "starting" else await self.refresh(item)
                if task.status in {"completed", "failed", "cancelled", "waiting", "paused"}:
                    values = self._status_summary(task)
                    result_message = None
                    if task.status == "completed":
                        state = await self.client.threads.get_state(str(task.id))
                        if task.role_id == "knowledge-researcher":
                            child = state.get("values", {})
                            values["knowledge_delivery"] = child.get("structured_response")
                            if item_ids is not None or offset is not None:
                                from src.agent.subagents.knowledge_researcher.finalize import delivery_page
                                from src.agent.subagents.knowledge_researcher.schemas import KnowledgeDelivery

                                full = child.get("full_knowledge_delivery") or values["knowledge_delivery"]
                                page = delivery_page(KnowledgeDelivery.model_validate(full), item_ids, offset or 0) if full else None
                                if page is None:
                                    return {"id": str(task.id), "status": "knowledgeItemsUnavailable"}
                                values["knowledge_delivery"] = page.model_dump(mode="json", by_alias=True)
                        messages = state.get("values", {}).get("messages", [])
                        result_message = next(
                            (message for message in reversed(messages)
                             if message.get("type") == "ai" and not message.get("tool_calls")),
                            None,
                        )
                        values["result"] = result_message.get("content") if result_message else None
                        values["images"] = [
                            block for message in messages
                            if message.get("type") == "tool" and isinstance(message.get("content"), list)
                            for block in message["content"]
                            if isinstance(block, dict) and block.get("type") == "image"
                        ][-4:]
                    if task.finished_at and task.reported_at != task.finished_at:
                        updated = task.model_copy(update={"reported_at": task.finished_at})
                        if result_message or values.get("knowledge_delivery"):
                            updated = task.record("reported", reported_at=task.finished_at,
                                                  message_id=result_message.get("id") if result_message else None)
                        await self.repository.save(updated)
                    return values
            if asyncio.get_running_loop().time() >= stop or task.run_id in {None, joined_run}:
                return self._status_summary(task)
            joined_run = task.run_id
            # Join only observes the exact dispatched run. Re-read the task under
            # its lock afterward because it may have paused or accepted a follow-up.
            try:
                async with asyncio.timeout_at(stop):
                    await self.client.runs.join(str(task.id), str(joined_run))
            except (TimeoutError, httpx.TimeoutException):
                pass

    async def list_tasks(self, parent: UUID) -> list[dict]:
        async with self.repository.lock(parent):
            tasks = await self.repository.list(parent)
            return [
                self._status_summary(await self.refresh(task)) for task in tasks
            ]

    @staticmethod
    def _status_summary(task):
        return {
            "id": str(task.id), "role": task.role_name, "task_name": task.task_name,
            "status": task.status, "started_at": task.started_at.isoformat(),
            "finished_at": task.finished_at.isoformat() if task.finished_at else None,
        }

    async def completions(self, parent: UUID, parent_run: UUID):
        async with self.repository.lock(parent):
            for task in await self.repository.list(parent, open_only=True):
                await self.refresh(task)
            return [
                self._status_summary(task) for task in await self.repository.list(parent)
                if task.parent_run_id != parent_run and task.finished_at and task.reported_at != task.finished_at
            ][-16:]
