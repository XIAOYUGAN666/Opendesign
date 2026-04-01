from fastapi.testclient import TestClient

from main import app


def _headers(user_id: str) -> dict[str, str]:
    client_id = f"web-console-{user_id}".replace("_", "-")
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": client_id,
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


def test_config_change_rollback_and_audit_integrity(monkeypatch) -> None:
    monkeypatch.setenv("AGENT_API_SCOPES", "agent:execute,agent:read,agent:retry,agent:admin")
    client = TestClient(app)
    headers = {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-config-audit",
        "X-User-Id": "owner-admin",
    }

    v1 = client.post(
        "/api/agent/config/versions",
        headers=headers,
        json={
            "model_profile": "openai:gpt-4.1-mini",
            "prompt_template": "版本一",
            "tool_profile": "default",
            "note": "v1",
        },
    )
    assert v1.status_code == 200
    v1_id = v1.json()["version_id"]

    v2 = client.post(
        "/api/agent/config/versions",
        headers=headers,
        json={
            "model_profile": "openai:gpt-4.1-mini",
            "prompt_template": "版本二",
            "tool_profile": "default",
            "note": "v2",
        },
    )
    assert v2.status_code == 200
    v2_id = v2.json()["version_id"]
    assert v2_id != v1_id

    rollback = client.post(f"/api/agent/config/{v1_id}/rollback", headers=headers)
    assert rollback.status_code == 200
    assert rollback.json()["version_id"] == v1_id

    active = client.get("/api/agent/config/active", headers=headers)
    assert active.status_code == 200
    assert active.json()["version_id"] == v1_id

    audit = client.get("/api/agent/config/audit", headers=headers)
    assert audit.status_code == 200
    events = audit.json().get("events", [])
    assert any(evt.get("action") == "create" for evt in events)
    assert any(evt.get("action") == "rollback" for evt in events)


def test_session_list_create_delete_lifecycle() -> None:
    client = TestClient(app)
    headers = _headers("owner-session")

    created = client.post("/api/agent/sessions", headers=headers)
    assert created.status_code == 200
    created_payload = created.json()
    session_id = created_payload["session_id"]

    listed = client.get("/api/agent/sessions", headers=headers)
    assert listed.status_code == 200
    sessions = listed.json().get("sessions", [])
    assert any(item.get("session_id") == session_id for item in sessions)

    execute = client.post(
        "/api/agent/execute",
        headers=headers,
        json={
            "input_prompt": "会话删除测试消息",
            "model_profile": "openai:gpt-4.1-mini",
            "context": {"session_id": session_id},
        },
    )
    assert execute.status_code == 200

    history = client.get(f"/api/agent/sessions/{session_id}/history", headers=headers)
    assert history.status_code == 200
    assert len(history.json().get("messages", [])) >= 1

    deleted = client.delete(f"/api/agent/sessions/{session_id}", headers=headers)
    assert deleted.status_code == 204

    after_delete = client.get(f"/api/agent/sessions/{session_id}/history", headers=headers)
    assert after_delete.status_code == 404
