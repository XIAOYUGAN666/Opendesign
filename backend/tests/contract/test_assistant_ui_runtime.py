import time

from fastapi.testclient import TestClient

from main import app


def _headers(user_id: str = "assistant-owner") -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console",
        "X-User-Id": user_id,
    }


def test_execute_status_contract_consistency() -> None:
    client = TestClient(app)
    session_id = "session_contract_consistency"
    execute = client.post(
        "/api/agent/execute",
        headers=_headers(),
        json={
            "input_prompt": "请给我一个结构分析步骤",
            "model_profile": "openai:gpt-4.1-mini",
            "context": {"session_id": session_id},
        },
    )
    assert execute.status_code == 200
    payload = execute.json()
    assert payload["status"] == "queued"
    assert "queue_position" in payload

    status = client.get(f"/api/agent/{payload['task_id']}/status", headers=_headers())
    assert status.status_code == 200
    status_payload = status.json()
    assert status_payload["task_id"] == payload["task_id"]
    assert status_payload["status"] in {"queued", "running", "completed", "failed", "cancelled"}
    assert "summary" in status_payload
    assert "can_retry" in status_payload


def test_retry_contract_and_ws_resume_ack() -> None:
    client = TestClient(app)
    session_id = "session_contract_retry"
    execute = client.post(
        "/api/agent/execute",
        headers=_headers(),
        json={
            "input_prompt": "触发失败后重试",
            "model_profile": "unknown:model",
            "context": {"session_id": session_id},
        },
    )
    assert execute.status_code == 200
    task_id = execute.json()["task_id"]

    deadline = time.time() + 5
    latest = None
    while time.time() < deadline:
        resp = client.get(f"/api/agent/{task_id}/status", headers=_headers())
        assert resp.status_code == 200
        latest = resp.json()
        if latest["status"] in {"failed", "completed"}:
            break
        time.sleep(0.1)

    assert latest is not None
    if latest["status"] == "failed":
        retry = client.post(f"/api/agent/{task_id}/retry", headers=_headers())
        assert retry.status_code == 200

    with client.websocket_connect(
        f"/api/agent/ws/agent/{task_id}?token=dev-local-key&tenant_id=demo-tenant&client_id=web-console&user_id=assistant-owner&last_event_seq=0"
    ) as ws:
        first = ws.receive_json()
        assert first["type"] in {"resume_ack", "progress", "result", "error", "cancel_ack"}


def test_timeout_error_and_cancel_contract_semantics() -> None:
    client = TestClient(app)
    session_id = "session_contract_cancel"

    execute = client.post(
        "/api/agent/execute",
        headers=_headers(),
        json={
            "input_prompt": "请执行并允许取消",
            "model_profile": "openai:gpt-4.1-mini",
            "context": {"session_id": session_id},
        },
    )
    assert execute.status_code == 200
    task_id = execute.json()["task_id"]

    cancel = client.post(f"/api/agent/{task_id}/cancel", headers=_headers())
    assert cancel.status_code == 200
    cancel_payload = cancel.json()
    assert cancel_payload["task_id"] == task_id
    assert cancel_payload["status"] in {"queued", "running", "cancelled", "failed"}

    with client.websocket_connect(
        f"/api/agent/ws/agent/{task_id}?token=dev-local-key&tenant_id=demo-tenant&client_id=web-console&user_id=assistant-owner&last_event_seq=0"
    ) as ws:
        seen = []
        deadline = time.time() + 5
        while time.time() < deadline:
            event = ws.receive_json()
            seen.append(event["type"])
            if event["type"] in {"cancel_ack", "result", "error"}:
                break

        assert any(name in {"cancel_ack", "result", "error"} for name in seen)


def test_config_version_apply_and_rollback_contract(monkeypatch) -> None:
    monkeypatch.setenv("AGENT_API_SCOPES", "agent:execute,agent:read,agent:retry,agent:admin")
    client = TestClient(app)

    create = client.post(
        "/api/agent/config/versions",
        headers=_headers(),
        json={
            "model_profile": "openai:gpt-4.1-mini",
            "prompt_template": "你是结构助手",
            "tool_profile": "default",
            "note": "contract create",
        },
    )
    assert create.status_code == 200
    created = create.json()
    assert created["active"] is True
    assert created["version_id"]

    active = client.get("/api/agent/config/active", headers=_headers())
    assert active.status_code == 200
    assert active.json()["version_id"] == created["version_id"]

    rollback = client.post(f"/api/agent/config/{created['version_id']}/rollback", headers=_headers())
    assert rollback.status_code == 200
    assert rollback.json()["active"] is True
