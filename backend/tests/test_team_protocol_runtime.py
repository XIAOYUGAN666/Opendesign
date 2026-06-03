from __future__ import annotations

from pathlib import Path

from app.agent.runtime.team import AgentTeamManager, AgentTeamStore


def test_shutdown_protocol_matches_response_by_request_id_and_type(
    tmp_path: Path,
) -> None:
    store = AgentTeamStore(tmp_path / "team.sqlite")
    manager = AgentTeamManager(store)

    request = manager.request_shutdown(
        thread_id="thread-a",
        teammate="alice",
        reason="Wrap up before stopping.",
    )

    assert request.protocol_type == "shutdown"
    assert request.status == "pending"
    teammate_inbox = store.consume_inbox(thread_id="thread-a", agent_name="alice")
    assert teammate_inbox[0].msg_type == "shutdown_request"
    assert teammate_inbox[0].metadata["request_id"] == request.request_id

    mismatch = manager.match_protocol_response(
        thread_id="thread-a",
        response_type="plan_approval_response",
        request_id=request.request_id,
        approve=True,
        response_content="wrong response type",
    )

    assert mismatch.ok is False
    assert mismatch.status == "type_mismatch"
    assert manager.snapshot(thread_id="thread-a")["protocols"][0]["status"] == "pending"

    store.send_message(
        thread_id="thread-a",
        from_agent="alice",
        to_agent="lead",
        content="Shutdown complete.",
        msg_type="shutdown_response",
        metadata={"request_id": request.request_id, "approve": True},
    )

    notifications = manager.collect_notifications(thread_id="thread-a")

    assert len(notifications) == 1
    assert request.request_id in notifications[0]
    protocol = manager.snapshot(thread_id="thread-a")["protocols"][0]
    assert protocol["status"] == "approved"
    assert protocol["response_content"] == "Shutdown complete."

    duplicate = manager.match_protocol_response(
        thread_id="thread-a",
        response_type="shutdown_response",
        request_id=request.request_id,
        approve=False,
        response_content="late duplicate",
    )

    assert duplicate.ok is False
    assert duplicate.status == "already_resolved"
    assert manager.snapshot(thread_id="thread-a")["protocols"][0]["status"] == "approved"


def test_plan_approval_protocol_review_sends_correlated_response(
    tmp_path: Path,
) -> None:
    store = AgentTeamStore(tmp_path / "team.sqlite")
    manager = AgentTeamManager(store)

    request = manager.submit_plan(
        thread_id="thread-a",
        from_agent="bob",
        plan="Refactor auth module in two small steps.",
    )

    assert request.protocol_type == "plan_approval"
    assert request.sender == "bob"
    assert request.target == "lead"
    lead_inbox = store.consume_inbox(thread_id="thread-a", agent_name="lead")
    assert lead_inbox[0].msg_type == "plan_approval_request"
    assert lead_inbox[0].metadata["request_id"] == request.request_id

    reviewed = manager.review_plan(
        thread_id="thread-a",
        request_id=request.request_id,
        approve=False,
        feedback="Split the database migration into a separate task.",
    )

    assert reviewed.ok is True
    assert reviewed.request is not None
    assert reviewed.request.status == "rejected"
    teammate_inbox = store.consume_inbox(thread_id="thread-a", agent_name="bob")
    assert teammate_inbox[0].msg_type == "plan_approval_response"
    assert teammate_inbox[0].metadata["request_id"] == request.request_id
    assert teammate_inbox[0].metadata["approve"] is False
    assert "database migration" in teammate_inbox[0].content


def test_protocol_requests_are_isolated_by_thread(tmp_path: Path) -> None:
    store = AgentTeamStore(tmp_path / "team.sqlite")
    manager = AgentTeamManager(store)
    request = manager.request_shutdown(thread_id="thread-a", teammate="alice")

    result = manager.match_protocol_response(
        thread_id="thread-b",
        response_type="shutdown_response",
        request_id=request.request_id,
        approve=True,
    )

    assert result.ok is False
    assert result.status == "unknown_request"
    assert manager.snapshot(thread_id="thread-b")["protocols"] == []
    assert manager.snapshot(thread_id="thread-a")["protocols"][0]["status"] == "pending"
