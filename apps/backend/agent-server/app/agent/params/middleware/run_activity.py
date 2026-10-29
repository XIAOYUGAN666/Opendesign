"""Root presentation facts; task execution and approval remain framework-owned."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from dataclasses import replace
from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID, uuid4

from langchain.agents import AgentState
from langchain.agents.middleware import AgentMiddleware
from langchain.agents.middleware.types import ModelRequest, ModelResponse
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import ensure_config
from langgraph.graph.ui import AnyUIMessage, push_ui_message, ui_message_reducer
from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    model_validator,
)
from pydantic.alias_generators import to_camel

from app.agent.run_context import EffectiveRunContext

_TASK_SCOPE: ContextVar[str | None] = ContextVar("activity_task_scope", default=None)


class ActivityIdentity(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, alias_generator=to_camel, populate_by_name=True
    )
    task_tool_call_id: str | None = Field(default=None, min_length=1, max_length=512)
    schema_version: Literal[1] = 1
    thread_id: UUID
    logical_run_id: UUID
    transport_run_id: UUID
    branch_checkpoint_id: str | None = Field(default=None, min_length=1, max_length=128)


class RunSummaryRecord(ActivityIdentity):
    record_kind: Literal["run"] = "run"
    started_at: AwareDatetime
    user_message_id: str | None = Field(default=None, min_length=1, max_length=512)
    terminal: Literal["complete", "error", "cancelled"] | None = None
    terminal_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def confirmed_terminal_time(self):
        if (self.terminal is None) != (self.terminal_at is None):
            raise ValueError("terminal requires its confirmed time")
        if self.terminal_at is not None and self.terminal_at < self.started_at:
            raise ValueError("terminal precedes admission")
        return self


class SourceActivityRecord(ActivityIdentity):
    record_kind: Literal["source"] = "source"
    source_message_id: str = Field(min_length=1, max_length=512)
    classification: Literal["commentary", "answer", "attention"]


RunActivityRecord = Annotated[
    RunSummaryRecord | SourceActivityRecord, Field(discriminator="record_kind")
]
_RECORD = TypeAdapter(RunActivityRecord)


class RunActivityState(AgentState):
    ui: Annotated[list[AnyUIMessage], ui_message_reducer]


class RunActivityMiddleware(AgentMiddleware):
    state_schema = RunActivityState

    def __init__(
        self,
        *,
        effective_run_context: EffectiveRunContext | None,
        scope: Literal["root", "task"] = "root",
    ):
        self.context = effective_run_context
        self.scope = scope

    def _run(self, state, runtime, *, create=False):
        if self.context is None:
            return None
        info = getattr(runtime, "execution_info", None)
        # Public node namespaces prefix nested graph scopes with parent|node.
        # No child/task identity is decoded; root facts belong only to root.
        task_id = _TASK_SCOPE.get() if self.scope == "task" else None
        if self.scope == "task" and task_id is None:
            return None
        if self.scope == "root" and info is not None and "|" in info.checkpoint_ns:
            return None
        cfg = ensure_config().get("configurable", {})
        try:
            transport = UUID(str(cfg["run_id"]))
            thread = UUID(str(cfg["thread_id"]))
        except (KeyError, TypeError, ValueError):
            return None
        if thread != self.context.thread_id:
            return None
        ui_id = f"run:{thread}:{self.context.logical_run_id}:{task_id or 'root'}"
        prior = next(
            (
                item
                for item in state.get("ui", [])
                if item.get("id") == ui_id and item.get("name") == "run_activity"
            ),
            None,
        )
        if prior is not None:
            record = _RECORD.validate_python(prior["props"])
            if (
                not isinstance(record, RunSummaryRecord)
                or record.thread_id != thread
                or record.logical_run_id != self.context.logical_run_id
            ):
                raise ValueError("activity identity mismatch")
            return record.model_copy(update={"transport_run_id": transport})
        if not create:
            return None
        checkpoint = (
            getattr(info, "checkpoint_id", None)
            if getattr(info, "thread_id", None)
            else None
        )
        return RunSummaryRecord(
            task_tool_call_id=task_id,
            thread_id=thread,
            logical_run_id=self.context.logical_run_id,
            transport_run_id=transport,
            branch_checkpoint_id=checkpoint if isinstance(checkpoint, str) else None,
            started_at=datetime.now(timezone.utc),
            user_message_id=next(
                (
                    message.id
                    for message in reversed(state.get("messages", []))
                    if isinstance(message, HumanMessage) and message.id
                ),
                None,
            ),
        )

    def _publish_run(self, record):
        push_ui_message(
            "run_activity",
            record.model_dump(mode="json", by_alias=True, exclude_none=True),
            id=f"run:{record.thread_id}:{record.logical_run_id}:{record.task_tool_call_id or 'root'}",
        )

    async def awrap_tool_call(self, request, handler):
        if request.tool_call.get("name") != "task":
            return await handler(request)
        token = _TASK_SCOPE.set(request.tool_call["id"])
        try:
            return await handler(request)
        finally:
            _TASK_SCOPE.reset(token)

    async def abefore_agent(self, state, runtime):
        record = self._run(state, runtime, create=True)
        if record is not None:
            self._publish_run(record)

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        response = await handler(request)
        record = self._run(request.state, request.runtime)
        if record is None:
            return response
        self._publish_run(record)
        # Official composition collects ExtendedModelResponse commands and
        # presents ModelResponse to outer handlers; those updates stay owned by it.
        messages = response.result
        classified = []
        for message in messages:
            if isinstance(message, AIMessage):
                if not message.id:
                    message = message.model_copy(update={"id": str(uuid4())})
                source = SourceActivityRecord(
                    task_tool_call_id=record.task_tool_call_id,
                    thread_id=record.thread_id,
                    logical_run_id=record.logical_run_id,
                    transport_run_id=record.transport_run_id,
                    branch_checkpoint_id=record.branch_checkpoint_id,
                    source_message_id=message.id,
                    classification="commentary" if message.tool_calls else "answer",
                )
                push_ui_message(
                    "run_activity",
                    source.model_dump(mode="json", by_alias=True, exclude_none=True),
                    id=f"run-source:{record.logical_run_id}:{record.task_tool_call_id or 'root'}:{message.id}",
                    message=message,
                )
            classified.append(message)
        return replace(response, result=classified)

    async def aafter_agent(self, state, runtime):
        # Placed first in application middleware: reverse-order after_agent
        # reaches this hook only after Workspace finish/finalize succeeded.
        record = self._run(state, runtime)
        if record is not None:
            self._publish_run(
                record.model_copy(
                    update={
                        "terminal": "complete",
                        "terminal_at": datetime.now(timezone.utc),
                    }
                )
            )
        # Errors/cancellation cannot safely write a graph update from teardown.
        # Their last checkpoint remains unconfirmed; the transport owns errors.
