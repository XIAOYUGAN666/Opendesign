from __future__ import annotations

from pathlib import Path

from app.agent.runtime.team import AgentTeamStore


def test_team_store_consumes_inbox_once_and_keeps_thread_isolation(
    tmp_path: Path,
) -> None:
    store = AgentTeamStore(tmp_path / "team.sqlite")

    member = store.register_member(
        thread_id="thread-a",
        name="alice",
        role="researcher",
        prompt="Inspect the project docs.",
    )
    store.send_message(
        thread_id="thread-a",
        from_agent="alice",
        to_agent="lead",
        content="Docs inspection finished.",
        msg_type="result",
    )
    store.send_message(
        thread_id="thread-b",
        from_agent="bob",
        to_agent="lead",
        content="Different thread.",
    )

    assert member.name == "alice"
    assert member.status == "active"
    assert store.consume_inbox(thread_id="thread-c", agent_name="lead") == []

    inbox = store.consume_inbox(thread_id="thread-a", agent_name="lead")

    assert len(inbox) == 1
    assert inbox[0].from_agent == "alice"
    assert inbox[0].to_agent == "lead"
    assert inbox[0].msg_type == "result"
    assert inbox[0].content == "Docs inspection finished."
    assert store.consume_inbox(thread_id="thread-a", agent_name="lead") == []

    snapshot = store.snapshot(thread_id="thread-a")
    assert snapshot["members"] == [store.get_member("thread-a", "alice").to_dict()]
    assert len(snapshot["messages"]) == 1
    assert snapshot["messages"][0]["consumed_at"] is not None


def test_team_store_rejects_duplicate_active_member(tmp_path: Path) -> None:
    store = AgentTeamStore(tmp_path / "team.sqlite")
    store.register_member(
        thread_id="thread-a",
        name="alice",
        role="researcher",
        prompt="Inspect docs.",
    )

    result = store.try_register_member(
        thread_id="thread-a",
        name="alice",
        role="tester",
        prompt="Run tests.",
    )

    assert result.ok is False
    assert result.status == "already_exists"
    assert result.member is not None
    assert result.member.role == "researcher"
