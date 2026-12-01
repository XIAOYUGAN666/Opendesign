"""Durable application association for LangGraph child threads and runs."""

from __future__ import annotations

import re
from asyncio import Lock, gather, timeout
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID, uuid4
from weakref import WeakValueDictionary

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph.message import add_messages
from langgraph.store.base import BaseStore
from pydantic import BaseModel, ConfigDict, Field

from src.agent.permission_profile.types import PermissionProfile

TaskStatus = Literal[
    "starting", "running", "waiting", "paused", "completed", "failed", "cancelled"
]
OPEN_TASK_STATUSES = ("starting", "running", "waiting", "paused")
MAX_OPEN_TASKS = 4
SERVER_LIFETIME = uuid4()
TASK_TOOL_NAMES = frozenset({
    "start_async_task", "list_async_tasks", "check_async_task", "wait_async_task",
    "update_async_task", "cancel_async_task",
})
_locks: WeakValueDictionary[UUID, Lock] = WeakValueDictionary()
_PATH_SEGMENT = re.compile(r"[a-z0-9_]+")


@dataclass(frozen=True, slots=True)
class AgentPath:
    value: str

    def __post_init__(self) -> None:
        parts = self.value.split("/")
        if parts[:2] != ["", "root"] or any(
            segment == "root" or not _PATH_SEGMENT.fullmatch(segment)
            for segment in parts[2:]
        ):
            raise ValueError("Invalid agent path")

    @classmethod
    def parse(cls, value: str) -> AgentPath:
        return cls(value)

    @property
    def is_root(self) -> bool:
        return self.value == "/root"

    def resolve(self, target: str) -> AgentPath:
        return self.parse(target if target.startswith("/") else f"{self.value}/{target}")

    def is_prefix_of(self, other: AgentPath) -> bool:
        return other == self or other.value.startswith(f"{self.value}/")

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True, slots=True)
class AgentId:
    team_id: UUID
    thread_id: UUID
    path: AgentPath


@dataclass(frozen=True, slots=True)
class TurnKey:
    thread_id: UUID
    logical_turn_id: UUID


@dataclass(frozen=True, slots=True)
class SampleKey:
    turn: TurnKey
    generation: int


class MessageKind(StrEnum):
    DISPATCH = "dispatch"
    MESSAGE = "message"
    FOLLOWUP = "followup"
    RESULT = "result"


class WaitOutcome(StrEnum):
    MAILBOX = "mailbox"
    STEERED = "steered"
    TIMED_OUT = "timed_out"


class TaskTool(BaseModel):
    model_config = ConfigDict(frozen=True)

    connector: str
    name: str
    schema_digest: str


class TaskEvent(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True)

    action: Literal["started", "queued", "updated", "reviewing", "waiting", "paused", "continued", "completed", "reported", "failed", "cancelled"]
    time: datetime = Field(default_factory=lambda: datetime.now(UTC))
    text: str | None = None
    message_id: str | None = Field(default=None, alias="messageId")
    run_id: UUID | None = Field(default=None, alias="runId")


class TaskRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: UUID
    parent_thread_id: UUID
    parent_run_id: UUID
    workspace_id: UUID
    workspace_binding_version: int
    role_id: str
    role_name: str
    source_name: str | None = None
    task_name: str
    tool_call_id: str | None = None
    package_version: str | None = None
    installation_id: str | None = None
    model: str
    reasoning_effort: str | None = None
    permission_profile: PermissionProfile
    permission_profile_revision: int
    allowed_tools: tuple[TaskTool, ...] = ()
    dispatch_id: UUID | None = None
    server_lifetime: UUID = Field(default_factory=lambda: SERVER_LIFETIME)
    followups: tuple[str, ...] = ()
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    finished_at: datetime | None = None
    reported_at: datetime | None = None
    run_id: UUID | None = None
    status: TaskStatus = "starting"
    events: tuple[TaskEvent, ...] = ()

    def record(self, action, text=None, *, message_id=None, event_run_id=None, **fields):
        return self.model_copy(update={
            **fields,
            "events": self.events + (TaskEvent(action=action, text=text, message_id=message_id, run_id=event_run_id),),
        })

    def accept_run(self, run_id: UUID) -> TaskRecord:
        events = self.events
        if events and events[-1].action in {"started", "updated"} and events[-1].run_id is None:
            events = (*events[:-1], events[-1].model_copy(update={"run_id": run_id}))
        return self.model_copy(update={"status": "running", "run_id": run_id, "events": events})


class TaskRepository:
    def __init__(self, store: BaseStore):
        self.store = store

    @staticmethod
    def namespace(parent: UUID) -> tuple[str, str]:
        return ("subagent_tasks", str(parent))

    @staticmethod
    def lock(parent: UUID) -> Lock:
        return _locks.setdefault(parent, Lock())

    async def read(self, parent: UUID, task: UUID) -> TaskRecord | None:
        item = await self.store.aget(self.namespace(parent), str(task))
        return None if item is None else TaskRecord.model_validate(item.value)

    async def list(self, parent: UUID, *, open_only: bool = False) -> list[TaskRecord]:
        namespace = self.namespace(parent)
        if open_only:
            batches = await gather(*(
                self.store.asearch(namespace, filter={"status": status}, limit=MAX_OPEN_TASKS)
                for status in OPEN_TASK_STATUSES
            ))
            results = [item for batch in batches for item in batch]
        else:
            results = []
            while True:
                page = await self.store.asearch(namespace, limit=100, offset=len(results))
                results.extend(page)
                if len(page) < 100:
                    break
        return [TaskRecord.model_validate(item.value) for item in results]

    async def save(self, task: TaskRecord) -> None:
        await self.store.aput(
            self.namespace(task.parent_thread_id), str(task.id), task.model_dump(mode="json"),
        )

    def review_writer(self, task: TaskRecord):
        from src.agent.middleware.task_sessions import presentation_write

        @presentation_write
        async def capture(text: str):
            async with timeout(1), self.lock(task.parent_thread_id):
                active = await self.read(task.parent_thread_id, task.id)
                if active and active.dispatch_id == task.dispatch_id and active.status in {"starting", "running"}:
                    if not active.events or (active.events[-1].action, active.events[-1].text) != ("reviewing", text):
                        await self.save(active.record("reviewing", text))

        return capture

    @staticmethod
    def progress_key(task: TaskRecord) -> tuple[tuple[str, str], str]:
        return ("subagent_transcripts", str(task.id)), str(task.dispatch_id)

    def progress_writer(self, task: TaskRecord):
        from src.agent.middleware.task_sessions import presentation_write

        namespace, key = self.progress_key(task)
        lock = Lock()
        messages = []

        @presentation_write
        async def capture(updates):
            nonlocal messages
            async with lock:
                messages = add_messages(messages, updates)
                await self.store.aput(namespace, key, {
                    "messages": [message.model_dump(mode="json") for message in messages],
                }, index=False)

        return capture

    async def read_progress(self, task: TaskRecord) -> list[dict]:
        item = await self.store.aget(*self.progress_key(task))
        return item.value["messages"] if item is not None else []

    async def clear_progress(self, task: TaskRecord) -> None:
        from src.agent.middleware.task_sessions import presentation_write

        await presentation_write(self.store.adelete)(*self.progress_key(task))

    async def pause_state(self, parent: UUID) -> dict | None:
        item = await self.store.aget(("subagent_sessions", str(parent)), "pause")
        return item.value if item is not None and item.value.get("paused") is True else None

    async def set_pause_state(self, parent: UUID, value: dict) -> None:
        await self.store.aput(("subagent_sessions", str(parent)), "pause", value)

    async def reserve(self, task: TaskRecord) -> bool:
        async with self.lock(task.parent_thread_id):
            if await self.read(task.parent_thread_id, task.id) is not None:
                return False
            if len(await self.list(task.parent_thread_id, open_only=True)) >= MAX_OPEN_TASKS:
                return False
            await self.save(task)
            return True


def delegated_messages(messages, description: str, *, mode: Literal["fork", "isolated"]):
    shared: list[dict[str, str]] = []
    if mode == "fork":
        for message in messages:
            if not isinstance(message, (HumanMessage, AIMessage)):
                continue
            content = message.content
            if not isinstance(content, str):
                content = "\n".join(
                    item if isinstance(item, str) else item["text"]
                    for item in content
                    if isinstance(item, str) or (
                        isinstance(item, dict) and item.get("type") == "text"
                        and isinstance(item.get("text"), str)
                    )
                )
            if content.strip():
                shared.append({
                    "role": "user" if isinstance(message, HumanMessage) else "assistant",
                    "content": content,
                })
    return [*shared, {"role": "user", "content": description}]
