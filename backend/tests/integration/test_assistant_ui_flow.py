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
