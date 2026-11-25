"""Durable read-only presentation of native task calls, using the official Store.

This does not resume or execute graphs. Each task owns its own presentation
writer; the native graph/checkpointer remains the execution authority.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from datetime import datetime, timezone
from functools import wraps
from typing import Literal
from uuid import UUID

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)
from pydantic.alias_generators import to_camel


class TaskSessionSummary(BaseModel):
    model_config = ConfigDict(
        extra="forbid", alias_generator=to_camel, populate_by_name=True
    )
    kind: Literal["summary"] = "summary"
    thread_id: UUID
    logical_run_id: UUID
    transport_run_id: UUID
    tool_call_id: str = Field(min_length=1, max_length=512)
    owner_message_id: str = Field(min_length=1, max_length=512)
    started_at: AwareDatetime
    terminal: Literal["complete", "error", "cancelled"] | None = None
    terminal_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def confirmed_terminal(self):
        if (self.terminal is None) != (self.terminal_at is None):
            raise ValueError("terminal requires its confirmed time")
        if self.terminal_at is not None and self.terminal_at < self.started_at:
            raise ValueError("terminal precedes task start")
        return self


class TaskSessionTranscript(BaseModel):
    model_config = ConfigDict(
        extra="forbid", alias_generator=to_camel, populate_by_name=True
    )
    kind: Literal["transcript"] = "transcript"
    thread_id: UUID
    tool_call_id: str = Field(min_length=1, max_length=512)
    logical_run_id: UUID
    messages: list[AnyMessage]


_LOGGER = logging.getLogger(__name__)


def presentation_write(method):
    @wraps(method)
    async def guarded(*args, **kwargs):
        try:
            return await method(*args, **kwargs)
        except Exception:
            # A presentation outage must never replay an already executed tool
            # or replace its original result/error with a storage error.
            _LOGGER.warning("task_session_presentation_unavailable")

    return guarded


class TaskSessionWriter:
    def __init__(self, store, summary):
        self.store = store
        self.summary = summary
        self.messages = []
        self.lock = asyncio.Lock()
        self.namespace = ("task-sessions", str(summary.thread_id))

    @presentation_write
    async def start(self):
        prior = await self.store.aget(
            self.namespace,
            f"summary:{self.summary.logical_run_id}:{self.summary.tool_call_id}",
        )
        if prior:
            record = TaskSessionSummary.model_validate(prior.value)
            if (record.thread_id, record.logical_run_id, record.tool_call_id, record.owner_message_id) != (
                self.summary.thread_id,
                self.summary.logical_run_id,
                self.summary.tool_call_id,
                self.summary.owner_message_id,
            ):
                raise ValueError("task presentation identity mismatch")
            if record.terminal:
                self.summary = record
                return
            transcript = await self.store.aget(
                self.namespace,
                f"transcript:{record.logical_run_id}:{record.tool_call_id}",
            )
            if transcript:
                self.messages = TaskSessionTranscript.model_validate(transcript.value).messages
            self.summary = record.model_copy(
                update={
                    "transport_run_id": self.summary.transport_run_id,
                }
            )
        await self.save_summary()

    async def save_summary(self):
        await self.store.aput(
            self.namespace,
            f"summary:{self.summary.logical_run_id}:{self.summary.tool_call_id}",
            self.summary.model_dump(mode="json", by_alias=True),
            index=False,
        )

    @presentation_write
    async def capture(self, messages):
        async with self.lock:
            if self.summary.terminal:
                return
            self.messages = add_messages(self.messages, messages)
            transcript = TaskSessionTranscript(
                thread_id=self.summary.thread_id,
                tool_call_id=self.summary.tool_call_id,
                logical_run_id=self.summary.logical_run_id,
                messages=self.messages,
            )
            await self.store.aput(
                self.namespace,
                f"transcript:{self.summary.logical_run_id}:{self.summary.tool_call_id}",
                transcript.model_dump(mode="json", by_alias=True),
                index=False,
            )

    @presentation_write
    async def finish(self, terminal):
        async with self.lock:
            if self.summary.terminal:
                return
            self.summary = self.summary.model_copy(
                update={"terminal": terminal, "terminal_at": datetime.now(timezone.utc)}
            )
            await self.save_summary()


CURRENT_TASK_SESSION: ContextVar[Callable[..., Awaitable[None]] | None] = ContextVar(
    "task_session_writer", default=None
)


async def capture_task_messages(messages):
    capture = CURRENT_TASK_SESSION.get()
    if capture is not None:
        await capture(messages)
