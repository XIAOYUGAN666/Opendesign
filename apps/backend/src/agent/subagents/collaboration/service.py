"""Same-deployment AsyncSubAgent launch over public Threads and Runs APIs."""

import asyncio
import logging
from contextlib import asynccontextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4, uuid5
from weakref import WeakValueDictionary

import httpx
from langchain_core.messages import AIMessage, HumanMessage
from langgraph_sdk import get_client

from .tasks import (
    MAX_OPEN_TASKS, OPEN_TASK_STATUSES, SERVER_LIFETIME, AgentId, AgentPath, ChildTurn,
    MailboxEntry, MailboxMessage, MessageKind, TaskRecord, TaskRepository, TurnKey,
    WaitOutcome, delegated_messages,
)

PLUGIN_SUBAGENT_GRAPH = "plugin_subagent"
KNOWLEDGE_SUBAGENT_GRAPH = "knowledge_subagent"
_CHILD_LOOPBACK = ContextVar("child_loopback", default=False)


logger = logging.getLogger(__name__)
_activity: WeakValueDictionary[UUID, asyncio.Event] = WeakValueDictionary()
_steered: set[TurnKey] = set()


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


    async def spawn_agent(
        self, caller: AgentId, parent_turn: TurnKey, authority: TaskRecord, message: str,
        intent: UUID, name: str, history, *, fork_turns: Literal["all", "none"] = "all",
    ) -> dict[str, str]:
        if not message.strip():
            raise ValueError("Empty agent message")
        await self._require_turn(caller, parent_turn)
        if authority.parent_thread_id != caller.thread_id or authority.parent_run_id != parent_turn.logical_turn_id:
            raise PermissionError("Agent is unavailable")
        child = await self.repository.reserve_spawn(caller, name, intent, authority.id)
        if isinstance(child, str):
            return {"status": child}
        async with self.repository.lock(child.thread_id):
            published = await self.repository.agent_for_thread(child.thread_id)
            if published is None:
                try:
                    await self.client.threads.create(
                        thread_id=str(child.thread_id), graph_id=graph_for_role(authority.role_id),
                        if_exists="do_nothing",
                        metadata={
                            "parent_thread_id": str(caller.thread_id),
                            "workspace_id": str(authority.workspace_id),
                            "subagent_name": authority.role_name,
                            "agent_path": str(child.path),
                        },
                    )
                except httpx.HTTPStatusError as error:
                    if 400 <= error.response.status_code < 500:
                        await self.repository.release_spawn(child)
                    raise
                await self.repository.publish_child_thread(
                    child, authority.model_copy(update={"id": child.thread_id}),
                )
            previous = await self.repository.latest_child_turn(child)
            if previous is not None and previous.run_id is not None:
                return {"agent_path": str(child.path)}
            root = await self._root_turn(caller, parent_turn)
            await self._send(MailboxMessage(
                intent, caller, child, MessageKind.DISPATCH, message, parent_turn.logical_turn_id,
                root, authority.reasoning_effort,
            ))
            inherited = self._fork_history(caller, history) if fork_turns == "all" else ()
            status = await self._start_pending(child, history=inherited)
            return {"agent_path": str(child.path)} if status == "running" else {"status": status}

    @staticmethod
    def _fork_history(caller: AgentId, history):
        return tuple({
            **message,
            "additional_kwargs": {"collaboration_history": {"source": str(caller.thread_id)}},
        } for message in delegated_messages(history, "", mode="fork")[:-1])

    @staticmethod
    def model_mail(entry: MailboxEntry) -> dict:
        message = entry.message
        return {
            "id": str(uuid5(message.sender.thread_id, str(message.id))), "role": "user", "content": message.body,
            "additional_kwargs": {"collaboration_mail": {
                "kind": message.kind.value, "sender": str(message.sender.path),
                "sender_thread_id": str(message.sender.thread_id), "sequence": entry.sequence, "message_id": str(message.id),
            }},
        }

    async def _require_turn(self, agent: AgentId, turn: TurnKey) -> None:
        if turn.thread_id != agent.thread_id or await self.repository.active_turn(agent) != turn:
            raise PermissionError("Agent turn is unavailable")

    async def _root_turn(self, agent: AgentId, turn: TurnKey) -> UUID | None:
        if agent.path.is_root:
            return turn.logical_turn_id
        launch = await self.repository.active_child_turn(agent)
        return launch.root_turn_id if launch is not None and launch.turn == turn else None

    async def _send(self, message: MailboxMessage) -> MailboxEntry:
        entry = await self.repository.enqueue(message)
        signal = _activity.get(message.recipient.thread_id)
        if signal is not None:
            signal.set()
        return entry

    async def send_message(self, caller: AgentId, turn: TurnKey, target: str, message: str, identity: UUID):
        await self._require_turn(caller, turn)
        recipient = await self._target(caller, target)
        entry = await self._send(MailboxMessage(
            identity, caller, recipient, MessageKind.MESSAGE, message, turn.logical_turn_id,
            await self._root_turn(caller, turn),
        ))
        return {"status": "queued", "message_id": str(entry.message.id)}

    async def followup_task(
        self, caller: AgentId, turn: TurnKey, target: str, message: str, identity: UUID,
        *, reasoning_effort: str | None = None,
    ):
        await self._require_turn(caller, turn)
        recipient = await self._target(caller, target)
        if recipient.path.is_root:
            raise PermissionError("Agent is unavailable")
        if reasoning_effort is not None:
            from src.agent.models.selection import resolve_model_selection

            authority = await self.repository.child_authority(recipient)
            resolve_model_selection(authority.model_copy(update={"reasoning_effort": reasoning_effort}), logger)
        entry = await self._send(MailboxMessage(
            identity, caller, recipient, MessageKind.FOLLOWUP, message, turn.logical_turn_id,
            await self._root_turn(caller, turn), reasoning_effort,
        ))
        async with self.repository.lock(recipient.thread_id):
            active = await self.repository.active_child_turn(recipient)
            status = "queued" if active is not None else await self._start_pending(recipient)
        return {"status": status, "message_id": str(entry.message.id)}

    async def _target(self, caller: AgentId, address: str) -> AgentId:
        agent = await self.repository.resolve_agent(caller, address)
        if agent is None:
            raise PermissionError("Agent is unavailable")
        return agent

    async def _start_pending(self, child: AgentId, *, history=()) -> str:
        launch = await self.repository.reserve_child_turn(child, uuid4(), history=history)
        if launch is None:
            return "pending_start"
        if launch.run_id is not None:
            return launch.status
        if not await self.repository.claim_launch(launch.turn):
            return await self._recover_launch(child, launch)
        authority = await self.repository.child_authority(child)
        batch = await self.repository.assign_pending(launch.turn)
        selected = set(launch.input_sequences)
        inputs = [*launch.history, *(self.model_mail(entry) for entry in batch.entries if entry.sequence in selected)]
        execution = self.launch_authority(authority, launch)
        try:
            run = await self.client.runs.create(
                str(child.thread_id), graph_for_role(execution.role_id), multitask_strategy="reject",
                input={"messages": inputs}, context={**self.run_context(execution), "collaboration_turn": str(launch.turn.logical_turn_id)},
                metadata={"collaboration_turn": str(launch.turn.logical_turn_id)}, durability="sync",
            )
        except (httpx.HTTPError, TimeoutError):
            return await self._recover_launch(child, launch)
        await self.repository.accept_launch(launch.turn, UUID(run["run_id"]))
        return "running"

    @staticmethod
    def launch_authority(authority: TaskRecord, launch: ChildTurn) -> TaskRecord:
        effort = authority.fixed_reasoning_effort or launch.reasoning_effort or authority.reasoning_effort
        return authority.model_copy(update={
            "dispatch_id": launch.turn.logical_turn_id,
            "logical_turn_id": launch.turn.logical_turn_id,
            "reasoning_effort": effort,
        })

    async def _recover_launch(self, child: AgentId, launch: ChildTurn) -> str:
        # SDK Runs.create cannot give the caller a stable run ID in advance.
        # The durable launch claim and exact request metadata prevent replay.
        offset = 0
        while True:
            runs = await self.client.runs.list(str(child.thread_id), limit=100, offset=offset)
            found = next((
                run["run_id"] for run in runs
                if run.get("metadata", {}).get("collaboration_turn") == str(launch.turn.logical_turn_id)
            ), None)
            if found is not None:
                await self.repository.accept_launch(launch.turn, UUID(found))
                return "running"
            if len(runs) < 100:
                return "launch_unconfirmed"
            offset += len(runs)


    async def observe_child_approval(self, child: AgentId, launch: ChildTurn, state):
        from src.agent.approvals.state_client import ApprovalStateClient

        pending = ApprovalStateClient.parse_pending(child.thread_id, state)
        if pending is None or pending.checkpoint_id is None:
            return None, None
        if pending.effective_run_context.logical_run_id != launch.turn.logical_turn_id:
            raise PermissionError("Approval belongs to a different turn")
        proposal = next((message for message in reversed(pending.messages) if message.get("type") == "ai"), {})
        generation = proposal.get("response_metadata", {}).get("collaboration_sample")
        if type(generation) is not int:
            raise PermissionError("Approval proposal is unavailable")
        pause = await self.repository.register_approval_pause(
            launch.turn, pending.checkpoint_id, tuple(item.interrupt_id for item in pending.interrupts),
            tuple(action.tool_call_id for item in pending.interrupts for action in item.payload.actions),
            expected_generation=generation,
        )
        return pause, pending

    async def resume_child_approval(self, child: AgentId, launch: ChildTurn, pause, snapshot, *, responses=None):
        from src.interfaces.langgraph.approval_resume import get_approval_resume_coordinator

        substitution = responses is None
        coordinator = get_approval_resume_coordinator()
        if substitution:
            decisions = {
                item.interrupt_id: {
                    "decisions": [{"type": "reject", "message": "Superseded before execution."} for _ in item.payload.actions],
                }
                for item in snapshot.interrupts
            }
            updates = {}
            claim = None
        else:
            async def read_pending(_):
                return snapshot
            claim = await coordinator.validate_and_claim(child.thread_id, responses, pending_reader=read_pending)
            decisions = {identity: decision.official_response() for identity, decision in claim.responses.items()}
            updates = {"thread_approval_grants": list(claim.grants)}
        try:
            resume = await self.repository.claim_approval(pause, substitution=substitution)
        except ValueError:
            if claim is not None:
                await coordinator.release_rejected(claim)
            raise
        if substitution:
            updates["collaboration_approval_resume"] = str(resume.resume_id)
        authority = self.launch_authority(await self.repository.child_authority(child), launch)
        try:
            await self._restore_approval_scope(authority, snapshot)
            run = await self.client.runs.create(
                str(child.thread_id), graph_for_role(authority.role_id), multitask_strategy="reject",
                checkpoint_id=resume.checkpoint_id, command={"resume": decisions, "update": updates},
                context={
                    **self.run_context(authority),
                    "collaboration_turn": str(launch.turn.logical_turn_id),
                    "collaboration_resume": str(resume.resume_id),
                },
                metadata={
                    "collaboration_turn": str(launch.turn.logical_turn_id),
                    "collaboration_resume": str(resume.resume_id),
                },
                durability="sync",
            )
        except (PermissionError, ValueError):
            await self.repository.abort_approval_resume(resume)
            if claim is not None:
                await coordinator.release_rejected(claim)
            raise
        except httpx.HTTPStatusError as error:
            if error.response.status_code in {400, 401, 403, 404, 422}:
                await self.repository.abort_approval_resume(resume)
                if claim is not None:
                    await coordinator.release_rejected(claim)
                raise
            return await self.recover_child_approval(child, resume)
        except (httpx.HTTPError, TimeoutError):
            return await self.recover_child_approval(child, resume)
        run_id = UUID(run["run_id"])
        await self.repository.accept_approval_resume(resume, run_id)
        if claim is not None:
            await coordinator.bind_accepted_resume(claim, f"/threads/{child.thread_id}/runs/{run_id}")
        return run_id

    async def recover_child_approval(self, child: AgentId, resume) -> UUID | None:
        offset = 0
        while True:
            runs = await self.client.runs.list(str(child.thread_id), limit=100, offset=offset)
            for run in runs:
                if run.get("metadata", {}).get("collaboration_resume") == str(resume.resume_id):
                    run_id = UUID(run["run_id"])
                    await self.repository.accept_approval_resume(resume, run_id)
                    return run_id
            if len(runs) < 100:
                return None
            offset += len(runs)

    async def reconcile_child(self, child: AgentId) -> str:
        async with self.repository.lock(child.thread_id):
            launch = await self.repository.active_child_turn(child)
            if launch is None:
                latest = await self.repository.latest_child_turn(child)
                return latest.status if latest else "idle"
            if launch.status == "reserved":
                return await self._start_pending(child)
            if launch.run_id is None:
                return await self._recover_launch(child, launch)
            run = await self.client.runs.get(str(child.thread_id), str(launch.run_id))
            phase = run["status"]
            if phase in {"pending", "running"}:
                if launch.interrupt_requested:
                    await self.client.runs.cancel(
                        str(child.thread_id), str(launch.run_id), wait=False, action="interrupt",
                    )
                return "running"
            state = await self.client.threads.get_state(str(child.thread_id))
            confirmed = self._checkpoint_mail(state, launch)
            await self.repository.ack_checkpoint(launch.turn, confirmed)
            if any(task.get("interrupts") for task in state.get("tasks", ())):
                await self.repository.set_child_waiting(launch.turn)
                pause, pending = await self.observe_child_approval(child, launch, state)
                if pause is not None and pending is not None:
                    if pause.resume_id is not None:
                        adopted = await self.recover_child_approval(child, pause)
                        if adopted is not None and adopted != launch.run_id:
                            return "running"
                    elif pause.state == "superseded":
                        adopted = await self.resume_child_approval(child, launch, pause, pending)
                        if adopted is not None:
                            return "running"
                return "waiting"
            if phase == "success":
                status = "completed"
                result = self._final_text(state, launch)
            elif phase == "interrupted":
                status, result = "cancelled", None
            else:
                status, result = "failed", "The child turn failed."
            parent = await self.repository.conclude_child(child, launch, status, result)
            if parent is not None and (signal := _activity.get(parent.thread_id)) is not None:
                signal.set()
            await self._release_turn_scope(launch.turn)
            return status

    @staticmethod
    async def _release_turn_scope(turn: TurnKey) -> None:
        from src.agent.plugins.run_scope import get_plugin_runtime_composition, release_logical_scope

        composition = get_plugin_runtime_composition()
        for scope in tuple(composition.logical_scopes.values()):
            if scope.thread_id == turn.thread_id and scope.logical_run_id == turn.logical_turn_id:
                await release_logical_scope(scope.reference, turn.thread_id)
                return

    @staticmethod
    def _checkpoint_mail(state, launch: ChildTurn) -> tuple[int, ...]:
        received = {
            message.get("additional_kwargs", {}).get("collaboration_mail", {}).get("sequence")
            for message in state.get("values", {}).get("messages", ())
        }
        return tuple(sequence for sequence in launch.input_sequences if sequence in received)

    @staticmethod
    def _final_text(state, launch: ChildTurn) -> str | None:
        messages = state.get("values", {}).get("messages", ())
        for message in reversed(messages):
            if message.get("additional_kwargs", {}).get("collaboration_mail", {}).get("sequence") in launch.input_sequences:
                return None
            if message.get("type") == "ai" and not message.get("tool_calls"):
                text = AIMessage(content=message.get("content", "")).text.strip()
                return text or None
        return None

    async def list_agents(self, caller: AgentId, prefix: str | None = None) -> list[dict]:
        path = AgentPath.parse("/root") if prefix is None else caller.path.resolve(prefix)
        result = []
        for agent in await self.repository.loaded_agents(caller, path):
            last = None if agent.path.is_root else await self.repository.latest_child_turn(agent)
            status = last.status if last else ("running" if await self.repository.active_turn(agent) else "idle")
            result.append({
                "agent_path": str(agent.path), "thread_id": str(agent.thread_id), "status": status,
                **({"result": last.result} if last and last.status == "completed" and last.result else {}),
            })
        return result

    async def interrupt_agent(self, caller: AgentId, address: str) -> dict[str, str]:
        child = await self._target(caller, address)
        if child.path.is_root or child == caller:
            raise PermissionError("Agent is unavailable")
        active = await self.repository.active_child_turn(child)
        if active is None:
            return {"status": "idle"}
        if await self.repository.request_child_interrupt(active.turn) and active.run_id is not None:
            await self.client.runs.cancel(
                str(child.thread_id), str(active.run_id), wait=False, action="interrupt",
            )
        return {"status": active.status}

    @staticmethod
    def notify_steer(turn: TurnKey) -> None:
        _steered.add(turn)
        signal = _activity.get(turn.thread_id)
        if signal is not None:
            signal.set()

    @staticmethod
    def clear_steer(turn: TurnKey) -> None:
        _steered.discard(turn)

    async def wait_agent(
        self, caller: AgentId, turn: TurnKey, *, timeout_seconds: float = 30,
    ) -> WaitOutcome:
        if not 0 <= timeout_seconds <= 3600:
            raise ValueError("Invalid wait timeout")
        await self._require_turn(caller, turn)
        signal = _activity.setdefault(caller.thread_id, asyncio.Event())
        try:
            async with asyncio.timeout(max(10, timeout_seconds)):
                while True:
                    signal.clear()
                    pending = await self.repository.has_pending(turn)
                    if await self.repository.has_steer(turn) or turn in _steered:
                        return WaitOutcome.STEERED
                    if pending:
                        return WaitOutcome.MAILBOX
                    await signal.wait()
        except TimeoutError:
            return WaitOutcome.TIMED_OUT


    async def steer_root(self, agent: AgentId, turn: TurnKey, identity: UUID, text: str) -> None:
        await self.repository.enqueue_steer(agent, turn, identity, text)
        self.notify_steer(turn)

    async def tick_children(self) -> None:
        from src.agent.approvals.state_client import ApprovalStateError
        from src.agent.plugins.errors import PluginRuntimeError

        for child in await self.repository.pollable_children():
            try:
                active = await self.repository.active_child_turn(child)
                if active is None:
                    async with self.repository.lock(child.thread_id):
                        await self._start_pending(child)
                else:
                    await self.reconcile_child(child)
            except (ApprovalStateError, PluginRuntimeError, PermissionError, ValueError, httpx.HTTPError, TimeoutError) as error:
                logger.warning("Collaboration child reconciliation deferred", extra={
                    "failure": type(error).__name__,
                })

    async def tick_roots(self) -> None:
        for turn, physical_id in await self.repository.active_root_runs():
            try:
                run = await self.client.runs.get(str(turn.thread_id), str(physical_id))
                if run["status"] in {"pending", "running"}:
                    continue
                state = await self.client.threads.get_state(str(turn.thread_id))
                if any(task.get("interrupts") for task in state.get("tasks", ())):
                    continue
                confirmed = tuple(
                    sequence for message in state.get("values", {}).get("messages", ())
                    if type(sequence := message.get("additional_kwargs", {}).get("collaboration_mail", {}).get("sequence")) is int
                )
                await self.repository.ack_checkpoint(turn, confirmed)
                await self.repository.finalize_turn(turn, physical_id=physical_id)
                self.clear_steer(turn)
            except httpx.HTTPStatusError as error:
                if error.response.status_code != 404:
                    raise
                logger.warning("Collaboration root run is unavailable for reconciliation")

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
        logical_run_id = task.logical_turn_id or task.id
        if (
            effective.thread_id != task.id
            or effective.logical_run_id != logical_run_id
            or effective.permission_profile_revision != task.permission_profile_revision
            or effective.workspace_binding_version != task.workspace_binding_version
            or effective.plugin_scope_ref is None
        ):
            raise ValueError("APPROVAL_RESPONSE_INVALID")
        try:
            _role_for_task(task)
            limits = {(tool.connector, tool.name): tool.schema_digest for tool in task.allowed_tools}
            await capture_logical_scope(
                task.id, logical_run_id, tool_limit=limits, restored_reference=effective.plugin_scope_ref,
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
