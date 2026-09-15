from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.runtime import ExecutionInfo, Runtime

from app.agent.params.middleware.turn_activity.contract import (
    TurnActivityStateV1,
    boundary_from_activity,
    complete_activity,
    new_running_activity,
    record_tool_activity,
)
from app.agent.params.middleware.turn_activity.middleware import TurnActivityMiddleware


NOW = datetime(2026, 9, 14, 4, 0, 0, 123456, tzinfo=timezone.utc)


def test_running_activity_serializes_exact_public_contract() -> None:
    activity = new_running_activity(
        activity_id="activity-1",
        initial_run_id="run-1",
        user_message_id="user-1",
        now=NOW,
    )

    assert activity.storage_value() == {
        "schemaVersion": 1,
        "activityId": "activity-1",
        "initialRunId": "run-1",
        "userMessageId": "user-1",
        "status": "running",
        "startedAt": "2026-09-14T04:00:00.123Z",
        "hasToolActivity": False,
        "elapsedKind": "graph_wall_clock",
        "includesApprovalWait": True,
    }


def test_completed_tool_activity_emits_boundary_and_clamps_backward_clock() -> None:
    running = new_running_activity(
        activity_id="activity-1",
        initial_run_id="run-1",
        user_message_id="user-1",
        now=NOW,
    )
    captured = record_tool_activity(
        running,
        assistant_message_id="assistant-1",
        boundary_parent_message_id="assistant-2",
    )
    completed = complete_activity(captured, now=NOW - timedelta(seconds=1))

    assert completed.elapsed_ms == 0
    boundary = boundary_from_activity(completed)
    assert boundary is not None
    assert boundary.storage_value() == completed.storage_value()


def test_completed_no_tool_activity_has_no_boundary() -> None:
    running = new_running_activity(
        activity_id="activity-1",
        initial_run_id="run-1",
        user_message_id="user-1",
        now=NOW,
    )
    completed = complete_activity(running, now=NOW + timedelta(seconds=2))
    assert completed.elapsed_ms == 2000
    assert boundary_from_activity(completed) is None


@pytest.mark.parametrize("bad_id", ["", "a\x00b", "x" * 513])
def test_invalid_ids_are_rejected(bad_id: str) -> None:
    with pytest.raises(ValidationError):
        new_running_activity(
            activity_id=bad_id,
            initial_run_id="run-1",
            user_message_id="user-1",
            now=NOW,
        )


@pytest.mark.parametrize(
    "changes",
    [
        {"startedAt": "2026-09-14T04:00:00+00:00"},
        {"startedAt": "2026-02-30T04:00:00.000Z"},
        {"status": "running", "completedAt": "2026-09-14T04:00:01.000Z"},
        {"status": "completed", "completedAt": "2026-09-14T04:00:01.000Z"},
        {"status": "completed", "elapsedMs": 1},
        {"status": "completed", "completedAt": "2026-09-14T04:00:01.000Z", "elapsedMs": -1},
        {"status": "completed", "completedAt": "2026-09-14T04:00:01.000Z", "elapsedMs": 1.5},
        {"status": "completed", "completedAt": "2026-09-14T04:00:01.000Z", "elapsedMs": True},
        {"status": "completed", "completedAt": "2026-09-14T04:00:01.000Z", "elapsedMs": 9_007_199_254_740_992},
        {"extra": "no"},
    ],
)
def test_invalid_contract_shapes_are_rejected(changes: dict[str, object]) -> None:
    value = new_running_activity(
        activity_id="activity-1",
        initial_run_id="run-1",
        user_message_id="user-1",
        now=NOW,
    ).storage_value()
    value.update(changes)
    with pytest.raises(ValidationError):
        TurnActivityStateV1.model_validate(value)


def _runtime(run_id: str | None = "run-1") -> Runtime:
    return Runtime(execution_info=ExecutionInfo("checkpoint-1", "", "task-1", "thread-1", run_id))


def _middleware(*times: datetime, ids: tuple[str, ...] = ("activity-1", "activity-2")) -> TurnActivityMiddleware:
    time_iter = iter(times or (NOW,))
    id_iter = iter(ids)
    return TurnActivityMiddleware(now=lambda: next(time_iter), new_id=lambda: next(id_iter))


def test_before_agent_uses_runtime_and_last_human_identity() -> None:
    update = _middleware(NOW).before_agent(
        {"messages": [HumanMessage(content="hello", id="user-1")]}, _runtime()
    )
    assert update is not None
    assert update["turn_activity"]["initialRunId"] == "run-1"
    assert update["turn_activity"]["userMessageId"] == "user-1"


def test_before_agent_reuses_same_running_turn_and_restarts_terminal_turn() -> None:
    middleware = _middleware(NOW, NOW + timedelta(seconds=3))
    messages = [HumanMessage(content="hello", id="user-1")]
    first = middleware.before_agent({"messages": messages}, _runtime())
    assert first is not None
    assert middleware.before_agent({"messages": messages, **first}, _runtime()) is None
    terminal = complete_activity(TurnActivityStateV1.model_validate(first["turn_activity"]), now=NOW)
    restarted = middleware.before_agent({"messages": messages, "turn_activity": terminal.storage_value()}, _runtime("run-2"))
    assert restarted is not None
    assert restarted["turn_activity"]["activityId"] == "activity-2"


def test_before_agent_requires_run_and_human_message_ids() -> None:
    middleware = _middleware(NOW)
    assert middleware.before_agent({"messages": [HumanMessage(content="hello")]}, _runtime()) is None
    assert middleware.before_agent({"messages": [HumanMessage(content="hello", id="user-1")]}, _runtime(None)) is None


def test_after_model_captures_first_and_latest_tool_call_parent() -> None:
    middleware = _middleware(NOW)
    running = new_running_activity(activity_id="activity-1", initial_run_id="run-1", user_message_id="user-1", now=NOW)
    first_ai = AIMessage(content="", id="assistant-1", tool_calls=[{"name": "a", "args": {}, "id": "tool-1", "type": "tool_call"}])
    first = middleware.after_model({"messages": [HumanMessage(content="go", id="user-1"), first_ai], "turn_activity": running.storage_value()}, _runtime())
    assert first is not None
    second_ai = AIMessage(content="", id="assistant-2", tool_calls=[{"name": "b", "args": {}, "id": "tool-2", "type": "tool_call"}])
    second = middleware.after_model({"messages": [HumanMessage(content="go", id="user-1"), first_ai, ToolMessage(content="ok", tool_call_id="tool-1"), second_ai], "turn_activity": first["turn_activity"]}, _runtime())
    assert second is not None
    assert second["turn_activity"]["assistantMessageId"] == "assistant-1"
    assert second["turn_activity"]["boundaryParentMessageId"] == "assistant-2"
    assert set(second) == {"turn_activity"}


def test_after_model_rejects_duplicate_tool_ids_and_stale_slice() -> None:
    middleware = _middleware(NOW)
    running = new_running_activity(activity_id="activity-1", initial_run_id="run-1", user_message_id="user-1", now=NOW)
    duplicate = AIMessage(content="", id="assistant-1", tool_calls=[{"name": "a", "args": {}, "id": "tool-1", "type": "tool_call"}, {"name": "b", "args": {}, "id": "tool-1", "type": "tool_call"}])
    assert middleware.after_model({"messages": [HumanMessage(content="go", id="user-1"), duplicate], "turn_activity": running.storage_value()}, _runtime()) is None
    assert middleware.after_model({"messages": [HumanMessage(content="old", id="other"), duplicate], "turn_activity": running.storage_value()}, _runtime()) is None


def test_after_agent_completes_and_pushes_boundary_on_exact_parent(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[tuple[object, ...], dict[str, object]]] = []
    monkeypatch.setattr("app.agent.params.middleware.turn_activity.middleware.push_ui_message", lambda *args, **kwargs: calls.append((args, kwargs)))
    middleware = _middleware(NOW + timedelta(seconds=5))
    running = record_tool_activity(new_running_activity(activity_id="activity-1", initial_run_id="run-1", user_message_id="user-1", now=NOW), assistant_message_id="assistant-1", boundary_parent_message_id="assistant-1")
    parent = AIMessage(content="", id="assistant-1", tool_calls=[{"name": "a", "args": {}, "id": "tool-1", "type": "tool_call"}])
    update = middleware.after_agent({"messages": [HumanMessage(content="go", id="user-1"), parent, ToolMessage(content="ok", tool_call_id="tool-1"), AIMessage(content="done", id="final-1")], "turn_activity": running.storage_value()}, _runtime())
    assert update is not None and update["turn_activity"]["elapsedMs"] == 5000
    assert calls[0][0][0] == "turn_activity_boundary"
    assert calls[0][1]["id"] == "turn-activity:activity-1"
    assert calls[0][1]["message"] is parent
    assert calls[0][1]["state_key"] == "ui"


def test_after_agent_does_not_finalize_pending_or_nonterminal_tool_call() -> None:
    running = record_tool_activity(new_running_activity(activity_id="activity-1", initial_run_id="run-1", user_message_id="user-1", now=NOW), assistant_message_id="assistant-1", boundary_parent_message_id="assistant-1")
    parent = AIMessage(content="", id="assistant-1", tool_calls=[{"name": "a", "args": {}, "id": "tool-1", "type": "tool_call"}])
    middleware = _middleware(NOW)
    base = {"messages": [HumanMessage(content="go", id="user-1"), parent], "turn_activity": running.storage_value()}
    assert middleware.after_agent({**base, "pending_permission_actions": [{"publicAction": {"tool_call_id": "tool-1"}}]}, _runtime()) is None
    assert middleware.after_agent(base, _runtime()) is None
