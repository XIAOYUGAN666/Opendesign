from fastapi.testclient import TestClient

from main import app


def _headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-us1-run",
        "X-User-Id": "user-us1",
        "X-Role": "user",
    }


def test_chat_run_create_contract() -> None:
    client = TestClient(app)

    create_session = client.post("/api/v1/chat/sessions", headers=_headers(), json={"title": "US1 run"})
    assert create_session.status_code == 201
    thread_id = create_session.json()["thread_id"]

    create_run = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs",
        headers=_headers(),
        json={"message": "请调研钢结构方案", "idempotency_key": "idem-us1-run"},
    )

    assert create_run.status_code == 202
    payload = create_run.json()
    assert payload["run_id"].startswith("run_")
    assert payload["status"] == "queued"
    assert "trace_id" in payload and payload["trace_id"]
