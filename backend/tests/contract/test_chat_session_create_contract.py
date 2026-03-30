from fastapi.testclient import TestClient

from main import app


def _headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-us1-session",
        "X-User-Id": "user-us1",
        "X-Role": "user",
    }


def test_chat_session_create_contract() -> None:
    client = TestClient(app)
    response = client.post("/api/v1/chat/sessions", headers=_headers(), json={"title": "US1 session"})

    assert response.status_code == 201
    payload = response.json()
    assert payload["thread_id"].startswith("th_")
    assert payload["status"] == "active"
    assert "created_at" in payload and payload["created_at"]
