"""Root presentation facts; task execution and approval remain framework-owned."""

from __future__ import annotations

import asyncio

from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from dataclasses import replace
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Annotated, Literal
from uuid import UUID, uuid4

from langchain.agents import AgentState
from langchain.agents.middleware import AgentMiddleware
from langchain.agents.middleware.types import ModelRequest, ModelResponse
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.runnables import ensure_config
from langgraph.graph.ui import AnyUIMessage, push_ui_message, ui_message_reducer
from langgraph.types import Command
from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationError,
    model_validator,
)
from pydantic.alias_generators import to_camel

from src.agent.runtime.run_context import EffectiveRunContext
from src.agent.plugins.catalog import PluginToolCatalog
from src.agent.middleware.task_sessions import (
    CURRENT_TASK_SESSION,
    TaskSessionSummary,
    TaskSessionWriter,
    capture_task_messages,
)
from langgraph.errors import GraphInterrupt

if TYPE_CHECKING:
    from src.agent.plugins.admission.catalog import RunPluginCatalog

_TASK_SCOPE: ContextVar[str | None] = ContextVar("activity_task_scope", default=None)


def current_activity_task_id() -> str | None:
    return _TASK_SCOPE.get()



class MCPToolDisplay(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, alias_generator=to_camel, populate_by_name=True
    )
    tool_call_id: str = Field(min_length=1, max_length=512)
    adapter_tool_name: str = Field(min_length=1, max_length=512)
    package_id: str = Field(min_length=1, max_length=128)
    source_identity: str = Field(min_length=1, max_length=256)
    native_tool_name: str = Field(min_length=1, max_length=512)
    title: str = Field(min_length=1, max_length=512)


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
    can_pause: bool | None = None
    can_steer: bool | None = None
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
    tool_displays: tuple[MCPToolDisplay, ...] = ()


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
        plugin_catalog: PluginToolCatalog | RunPluginCatalog | None = None,
        collaboration_repository=None,
        can_pause_root: bool = False,
    ):
        self.context = effective_run_context
        self.scope = scope
        self.plugin_catalog = plugin_catalog
        self.collaboration_repository = collaboration_repository
        self.can_pause_root = can_pause_root

    def tool_displays(self, calls) -> tuple[MCPToolDisplay, ...]:
        if self.plugin_catalog is None:
            return ()
        display_entry = getattr(self.plugin_catalog, "display_entry", None)
        displays = []
        for call in calls:
            entry = (
                display_entry(call) if display_entry is not None
                else self.plugin_catalog.tools_by_adapter_name.get(call.get("name"))
            )
            if entry is None or entry.plugin_identity is None:
                continue
            metadata = entry.metadata.get("mcp", {})
            tool = metadata.get("tool", {}) if isinstance(metadata, dict) else {}
            annotations = tool.get("annotations", {}) if isinstance(tool, dict) else {}
            candidates = [
                tool.get("title") if isinstance(tool, dict) else None,
                annotations.get("title") if isinstance(annotations, dict) else None,
                entry.native_tool_name,
            ]
            title = next(
                value.strip()
                for value in candidates
                if isinstance(value, str) and value.strip()
            )
            try:
                displays.append(MCPToolDisplay(
                    tool_call_id=call.get("id"),
                    adapter_tool_name=call.get("name"),
                    package_id=entry.plugin_identity.packageId,
                    source_identity=entry.plugin_identity.sourceIdentity,
                    native_tool_name=entry.native_tool_name,
                    title=title[:512],
                ))
            except ValidationError:
                continue  # Optional display facts cannot reject the original source.
        return tuple(displays)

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
            result = await handler(request)
            if self.scope == "task":
                messages = (
                    result.update.get("messages", [])
                    if isinstance(result, Command) and isinstance(result.update, dict)
                    else [result]
                )
                await capture_task_messages(
                    [*request.state.get("messages", []), *messages]
                )
            return result
        token = _TASK_SCOPE.set(request.tool_call["id"])
        writer = None
        session_token = None
        try:
            if (
                self.context is not None
                and getattr(getattr(request, "runtime", None), "store", None)
                is not None
            ):
                writer = TaskSessionWriter(
                    request.runtime.store,
                    TaskSessionSummary(
                        thread_id=self.context.thread_id,
                        logical_run_id=self.context.logical_run_id,
                        transport_run_id=UUID(
                            str(
                                ensure_config()
                                .get("configurable", {})
                                .get("run_id", self.context.logical_run_id)
                            )
                        ),
                        owner_message_id=next(
                            message.id
                            for message in reversed(request.state["messages"])
                            if isinstance(message, AIMessage)
                            and any(
                                call["id"] == request.tool_call["id"]
                                for call in message.tool_calls
                            )
                        ),
                        tool_call_id=request.tool_call["id"],
                        started_at=datetime.now(timezone.utc).isoformat(),
                    ),
                )
                await writer.start()
                session_token = CURRENT_TASK_SESSION.set(writer.capture)
            result = await handler(request)
            if writer is not None:
                returned = result
                if isinstance(result, Command) and isinstance(result.update, dict):
                    returned = next((
                        message for message in result.update.get("messages", ())
                        if isinstance(message, ToolMessage)
                        and message.tool_call_id == request.tool_call["id"]
                    ), None)
                terminal = "error" if getattr(returned, "status", None) == "error" else "complete"
                if request.tool_call.get("args", {}).get("subagent_type") == "knowledge-researcher":
                    from src.agent.subagents.knowledge_researcher.schemas import KnowledgeDelivery

                    content = getattr(returned, "content", None)
                    if isinstance(content, str) and len(content) <= 128_000:
                        try:
                            if KnowledgeDelivery.model_validate_json(content).outcome == "failed":
                                terminal = "error"
                        except ValueError:
                            pass
                await writer.finish(terminal)
            return result
        except GraphInterrupt:
            raise
        except BaseException as error:
            if writer is not None:
                await asyncio.shield(
                    writer.finish(
                        "cancelled"
                        if isinstance(error, asyncio.CancelledError)
                        else "error"
                    )
                )
            raise
        finally:
            if session_token is not None:
                CURRENT_TASK_SESSION.reset(session_token)
            _TASK_SCOPE.reset(token)

    async def abefore_agent(self, state, runtime):
        if self.scope == "task":
            await capture_task_messages(state.get("messages", []))
        record = self._run(state, runtime, create=True)
        if record is not None:
            if self.can_pause_root and self.scope == "root" and not record.task_tool_call_id:
                record = record.model_copy(update={"can_pause": True})
            if self.collaboration_repository is not None:
                from src.agent.subagents.collaboration.tasks import TurnKey

                can_steer = await self.collaboration_repository.can_steer(TurnKey(record.thread_id, record.logical_run_id))
                record = record.model_copy(update={"can_steer": can_steer})
            self._publish_run(record)

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        response = await handler(request)
        if self.scope == "task":
            await capture_task_messages([*request.state.get("messages", []), *response.result])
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
                    tool_displays=self.tool_displays(message.tool_calls),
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
        if self.scope == "task":
            await capture_task_messages(state.get("messages", []))
        # Placed first in application middleware: reverse-order after_agent
        # reaches this hook only after Workspace finish/finalize succeeded.
        record = self._run(state, runtime)
        if record is not None:
            self._publish_run(
                record.model_copy(
                    update={
                        "terminal": "complete",
                        "can_pause": None,
                        "can_steer": None,
                        "terminal_at": datetime.now(timezone.utc),
                    }
                )
            )
        # Errors/cancellation cannot safely write a graph update from teardown.
        # Their last checkpoint remains unconfirmed; the transport owns errors.
