from __future__ import annotations

import time
from pathlib import Path

from app.agent.runtime.task_system import AgentTaskStore
from app.agent.runtime.team import (
    AgentTeamManager,
    AgentTeamStore,
    TeamIdleLoopService,
    TeamPermissionGate,
)


def test_idle_loop_processes_shutdown_without_consuming_regular_messages(
    tmp_path: Path,
) -> None:
    store = AgentTeamStore(tmp_path / "team.sqlite")
    manager = AgentTeamManager(store)
    manager.spawn_teammate(
        thread_id="thread-a",
        name="alice",
        role="reviewer",
        prompt="Review the team runtime.",
    )
    manager.send_message(
        thread_id="thread-a",
        from_agent="lead",
        to_agent="alice",
        content="Ordinary follow-up.",
    )
    idle_loop = TeamIdleLoopService(manager)

    step = idle_loop.process_once(thread_id="thread-a", teammate="alice")

    assert step.processed == 0
    ordinary = store.consume_inbox(thread_id="thread-a", agent_name="alice")
    assert [message.msg_type for message in ordinary] == ["task_assignment", "message"]

    request = manager.request_shutdown(
        thread_id="thread-a",
        teammate="alice",
        reason="Work is complete.",
    )
    step = idle_loop.process_once(thread_id="thread-a", teammate="alice")

    assert step.processed == 1
    assert step.should_stop is True
    assert manager.snapshot(thread_id="thread-a")["members"][0]["status"] == "completed"
    notifications = manager.collect_notifications(thread_id="thread-a")
    assert "shutdown_response" in notifications[0]
    assert request.request_id in notifications[0]
    assert manager.snapshot(thread_id="thread-a")["protocols"][0]["status"] == "approved"


def test_idle_loop_background_thread_waits_for_shutdown_request(tmp_path: Path) -> None:
    store = AgentTeamStore(tmp_path / "team.sqlite")
    manager = AgentTeamManager(store)
    manager.spawn_teammate(
        thread_id="thread-a",
        name="alice",
        role="reviewer",
        prompt="Review the team runtime.",
    )
    idle_loop = TeamIdleLoopService(manager, poll_interval_seconds=0.01)

    idle_loop.start(thread_id="thread-a", teammate="alice")
    manager.request_shutdown(thread_id="thread-a", teammate="alice")

    deadline = time.monotonic() + 1
    while time.monotonic() < deadline and idle_loop.is_running(
        thread_id="thread-a",
        teammate="alice",
    ):
        time.sleep(0.01)

    assert idle_loop.is_running(thread_id="thread-a", teammate="alice") is False
    assert manager.snapshot(thread_id="thread-a")["members"][0]["status"] == "completed"


def test_idle_loop_auto_claims_first_available_task_without_consuming_inbox(
    tmp_path: Path,
) -> None:
    task_store = AgentTaskStore(tmp_path / "tasks.sqlite")
    ready = task_store.create_task(subject="implement autonomous claim")
    blocked_dependency = task_store.create_task(subject="blocked dependency")
    task_store.create_task(
        subject="wait for dependency",
        blocked_by=[blocked_dependency.id],
    )
    manager = AgentTeamManager(
        AgentTeamStore(tmp_path / "team.sqlite"),
        task_store=task_store,
    )
    manager.spawn_teammate(
        thread_id="thread-a",
        name="alice",
        role="backend",
        prompt="Watch the task board.",
    )
    idle_loop = TeamIdleLoopService(manager)

    step = idle_loop.process_once(thread_id="thread-a", teammate="alice")

    claimed = task_store.get_task(ready.id)
    assert step.processed == 0
    assert step.should_stop is False
    assert claimed.status == "in_progress"
    assert claimed.owner == "alice"
    assert manager.snapshot(thread_id="thread-a")["members"][0]["status"] == "active"
    ordinary = manager.store.consume_inbox(thread_id="thread-a", agent_name="alice")
    assert [message.msg_type for message in ordinary] == ["task_assignment"]
    notifications = manager.collect_notifications(thread_id="thread-a")
    assert len(notifications) == 1
    assert "task_claimed" in notifications[0]
    assert ready.id in notifications[0]


def test_idle_loop_prioritizes_shutdown_over_auto_claim(tmp_path: Path) -> None:
    task_store = AgentTaskStore(tmp_path / "tasks.sqlite")
    task = task_store.create_task(subject="do not claim before shutdown")
    manager = AgentTeamManager(
        AgentTeamStore(tmp_path / "team.sqlite"),
        task_store=task_store,
    )
    manager.spawn_teammate(
        thread_id="thread-a",
        name="alice",
        role="backend",
        prompt="Watch the task board.",
    )
    request = manager.request_shutdown(thread_id="thread-a", teammate="alice")
    idle_loop = TeamIdleLoopService(manager)

    step = idle_loop.process_once(thread_id="thread-a", teammate="alice")

    assert step.processed == 1
    assert step.should_stop is True
    assert task_store.get_task(task.id).status == "pending"
    notifications = manager.collect_notifications(thread_id="thread-a")
    assert "shutdown_response" in notifications[0]
    assert request.request_id in notifications[0]


def test_permission_gate_bubbles_high_risk_tool_without_executing(
    tmp_path: Path,
) -> None:
    store = AgentTeamStore(tmp_path / "team.sqlite")
    manager = AgentTeamManager(store)
    gate = TeamPermissionGate(manager)
    calls: list[str] = []

    result = gate.run_or_request(
        thread_id="thread-a",
        teammate="alice",
        tool_name="mcp__design__create_member",
        args={"member_id": 7},
        risk_level="high",
        execute=lambda: calls.append("executed") or "created",
    )

    assert calls == []
    assert result.ok is False
    assert result.status == "approval_required"
    assert result.request is not None
    assert result.request.protocol_type == "permission_approval"
    lead_inbox = store.consume_inbox(thread_id="thread-a", agent_name="lead")
    assert lead_inbox[0].msg_type == "permission_approval_request"
    assert lead_inbox[0].metadata["request_id"] == result.request.request_id

    reviewed = manager.review_permission(
        thread_id="thread-a",
        request_id=result.request.request_id,
        approve=True,
        feedback="Approved after user review.",
    )

    assert reviewed.ok is True
    teammate_inbox = store.consume_inbox(thread_id="thread-a", agent_name="alice")
    assert teammate_inbox[0].msg_type == "permission_approval_response"
    assert teammate_inbox[0].metadata["approve"] is True


def test_permission_gate_runs_read_only_tool_immediately(tmp_path: Path) -> None:
    manager = AgentTeamManager(AgentTeamStore(tmp_path / "team.sqlite"))
    gate = TeamPermissionGate(manager)

    result = gate.run_or_request(
        thread_id="thread-a",
        teammate="alice",
        tool_name="mcp__docs__get_member",
        args={"member_id": 7},
        risk_level="read",
        execute=lambda: "member data",
    )

    assert result.ok is True
    assert result.status == "executed"
    assert result.output == "member data"


def test_manager_can_start_idle_loop_when_teammate_is_spawned(tmp_path: Path) -> None:
    manager = AgentTeamManager(
        AgentTeamStore(tmp_path / "team.sqlite"),
        enable_idle_loops=True,
        idle_poll_interval_seconds=0.01,
    )
    try:
        manager.spawn_teammate(
            thread_id="thread-a",
            name="alice",
            role="reviewer",
            prompt="Review the team runtime.",
        )

        assert manager.is_idle_loop_running(thread_id="thread-a", teammate="alice") is True
        manager.request_shutdown(thread_id="thread-a", teammate="alice")
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline and manager.is_idle_loop_running(
            thread_id="thread-a",
            teammate="alice",
        ):
            time.sleep(0.01)

        assert manager.is_idle_loop_running(thread_id="thread-a", teammate="alice") is False
        assert manager.snapshot(thread_id="thread-a")["members"][0]["status"] == "completed"
    finally:
        manager.stop_idle_loops()
