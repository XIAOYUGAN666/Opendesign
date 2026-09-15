from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from typing import Annotated, NotRequired
from uuid import uuid4

from langchain.agents.middleware import AgentMiddleware, AgentState
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph.ui import AnyUIMessage, push_ui_message, ui_message_reducer

from app.agent.params.middleware.turn_activity.contract import (
    TurnActivityStateV1,
    boundary_from_activity,
    complete_activity,
    new_running_activity,
    record_tool_activity,
)


class TurnActivityMiddlewareState(AgentState):
    turn_activity: NotRequired[dict[str, object]]
    ui: Annotated[list[AnyUIMessage], ui_message_reducer]


def _safe_id(value: object) -> str | None:
    if not isinstance(value, str) or not value or len(value) > 512:
        return None
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        return None
    return value


def _activity(value: object) -> TurnActivityStateV1 | None:
    try:
        return TurnActivityStateV1.model_validate(value)
    except Exception:
        return None


def _last_human(messages: Sequence[object]) -> tuple[int, HumanMessage] | None:
    for index in range(len(messages) - 1, -1, -1):
        message = messages[index]
        if isinstance(message, HumanMessage):
            return index, message
    return None


def _tool_ids(message: object) -> tuple[str, ...] | None:
    if not isinstance(message, AIMessage) or not message.tool_calls:
        return None
    ids = tuple(call.get("id") for call in message.tool_calls)
    if any(_safe_id(value) is None for value in ids) or len(set(ids)) != len(ids):
        return None
    return ids  # type: ignore[return-value]


def _pending_ids(value: object) -> set[str] | None:
    if not isinstance(value, list) or not value:
        return None
    result: list[str] = []
    for item in value:
        if not isinstance(item, Mapping):
            return None
        public = item.get("publicAction")
        if not isinstance(public, Mapping):
            return None
        identifier = _safe_id(public.get("tool_call_id"))
        if identifier is None:
            return None
        result.append(identifier)
    if len(set(result)) != len(result):
        return None
    return set(result)


class TurnActivityMiddleware(AgentMiddleware[TurnActivityMiddlewareState, object]):
    state_schema = TurnActivityMiddlewareState

    def __init__(self, *, now: Callable[[], datetime] | None = None, new_id: Callable[[], str] | None = None) -> None:
        self._now = now or (lambda: datetime.now(timezone.utc))
        self._new_id = new_id or (lambda: str(uuid4()))

    def before_agent(self, state, runtime):
        execution_info = getattr(runtime, "execution_info", None)
        run_id = _safe_id(getattr(execution_info, "run_id", None))
        messages = state.get("messages") or []
        human_entry = _last_human(messages)
        if run_id is None or human_entry is None:
            return None
        _, human = human_entry
        user_id = _safe_id(human.id)
        if user_id is None:
            return None

        existing = _activity(state.get("turn_activity"))
        if existing is not None and existing.status == "running" and existing.user_message_id == user_id:
            if existing.initial_run_id == run_id:
                return None
            pending = _pending_ids(state.get("pending_permission_actions"))
            last_tool = next((message for message in reversed(messages) if _tool_ids(message)), None)
            if (
                pending is not None
                and isinstance(last_tool, AIMessage)
                and _safe_id(last_tool.id) == existing.boundary_parent_message_id
                and set(_tool_ids(last_tool) or ()) == pending
            ):
                return None

        created = new_running_activity(
            activity_id=self._new_id(), initial_run_id=run_id, user_message_id=user_id, now=self._now()
        )
        return {"turn_activity": created.storage_value()}

    def after_model(self, state, runtime):
        del runtime
        existing = _activity(state.get("turn_activity"))
        messages = state.get("messages") or []
        if existing is None or existing.status != "running":
            return None
        human_entry = _last_human(messages)
        if human_entry is None or _safe_id(human_entry[1].id) != existing.user_message_id:
            return None
        current = messages[human_entry[0] + 1 :]
        message = next((item for item in reversed(current) if isinstance(item, AIMessage)), None)
        if message is None or _tool_ids(message) is None:
            return None
        message_id = _safe_id(message.id)
        if message_id is None:
            return None
        updated = record_tool_activity(
            existing,
            assistant_message_id=message_id,
            boundary_parent_message_id=message_id,
        )
        return {"turn_activity": updated.storage_value()}

    def after_agent(self, state, runtime):
        del runtime
        existing = _activity(state.get("turn_activity"))
        messages = state.get("messages") or []
        if existing is None or existing.status != "running" or _pending_ids(state.get("pending_permission_actions")) is not None:
            return None
        human_entry = _last_human(messages)
        if human_entry is None or _safe_id(human_entry[1].id) != existing.user_message_id:
            return None
        current = messages[human_entry[0] + 1 :]
        if not current or not isinstance(current[-1], AIMessage) or current[-1].tool_calls:
            return None
        tool_messages = [message for message in current if _tool_ids(message) is not None]
        if existing.has_tool_activity:
            if not tool_messages:
                return None
            first_id = _safe_id(tool_messages[0].id)
            last_id = _safe_id(tool_messages[-1].id)
            if first_id != existing.assistant_message_id or last_id != existing.boundary_parent_message_id:
                return None
        completed = complete_activity(existing, now=self._now())
        boundary = boundary_from_activity(completed)
        if boundary is not None:
            parent = tool_messages[-1]
            push_ui_message(
                "turn_activity_boundary",
                boundary.storage_value(),
                id=f"turn-activity:{boundary.activity_id}",
                message=parent,
                state_key="ui",
            )
        return {"turn_activity": completed.storage_value()}


def create_turn_activity_middleware() -> TurnActivityMiddleware:
    return TurnActivityMiddleware()
