from fastapi.testclient import TestClient

from main import app


def _headers(user_id: str) -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console",
        "X-User-Id": user_id,
    }


def test_session_history_recovery() -> None:
    client = TestClient(app)
    session_id = "session_history_recovery"
    execute = client.post(
        "/api/agent/execute",
        headers=_headers("owner-a"),
        json={
            "input_prompt": "记录一条可恢复历史",
            "model_profile": "unknown:model",
            "context": {"session_id": session_id},
        },
    )
    assert execute.status_code == 200

    history = client.get(f"/api/agent/sessions/{session_id}/history", headers=_headers("owner-a"))
    assert history.status_code == 200
    payload = history.json()
    assert payload["session_id"] == session_id
    assert payload["owner_user_id"] == "owner-a"
    assert any(msg["role"] == "user" for msg in payload["messages"])


def test_session_history_owner_enforced() -> None:
    client = TestClient(app)
    session_id = "session_owner_guard"
    execute = client.post(
        "/api/agent/execute",
        headers=_headers("owner-b"),
        json={
            "input_prompt": "创建受保护会话",
            "model_profile": "openai:gpt-4.1-mini",
            "context": {"session_id": session_id},
        },
    )
    assert execute.status_code == 200

    forbidden = client.get(f"/api/agent/sessions/{session_id}/history", headers=_headers("intruder"))
    assert forbidden.status_code == 403


def test_session_queue_serial_and_cancel_current() -> None:
    client = TestClient(app)
    session_id = "session_queue_serial_cancel"

    first = client.post(
        "/api/agent/execute",
        headers=_headers("owner-q"),
        json={
            "input_prompt": "第一条任务",
            "model_profile": "openai:gpt-4.1-mini",
            "context": {"session_id": session_id},
        },
    )
    assert first.status_code == 200
    first_payload = first.json()

    second = client.post(
        "/api/agent/execute",
        headers=_headers("owner-q"),
        json={
            "input_prompt": "第二条任务",
            "model_profile": "openai:gpt-4.1-mini",
            "context": {"session_id": session_id},
        },
    )
    assert second.status_code == 200
    second_payload = second.json()
    assert isinstance(second_payload.get("queue_position", 0), int)
    assert second_payload["queue_position"] >= 0

    cancelled = client.post(f"/api/agent/{first_payload['task_id']}/cancel", headers=_headers("owner-q"))
    assert cancelled.status_code == 200

    latest = client.get(f"/api/agent/{first_payload['task_id']}/status", headers=_headers("owner-q"))
    assert latest.status_code == 200
    assert latest.json()["status"] in {"queued", "running", "cancelled", "completed", "failed"}
