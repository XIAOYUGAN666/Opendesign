from __future__ import annotations

from fastapi.testclient import TestClient

from app.state.run_state_store import RUN_STATE_STORE
from main import app


def _headers(user_id: str = "dev-user") -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console",
        "X-User-Id": user_id,
        "X-Role": "user",
    }


def test_chat_session_list_and_delete_contract() -> None:
    client = TestClient(app)
    RUN_STATE_STORE.reset_for_tests()

    first = client.post(
        "/api/v1/chat/sessions",
        headers=_headers(),
        json={"title": "first session"},
    )
    second = client.post(
        "/api/v1/chat/sessions",
        headers=_headers(),
        json={"title": "second session"},
    )

    assert first.status_code == 201
    assert second.status_code == 201
    first_thread_id = first.json()["thread_id"]
    second_thread_id = second.json()["thread_id"]

    listed = client.get("/api/v1/chat/sessions", headers=_headers())

    assert listed.status_code == 200
    sessions = listed.json()["sessions"]
    thread_ids = {item["thread_id"] for item in sessions}
    assert {first_thread_id, second_thread_id}.issubset(thread_ids)
    assert all(item["status"] == "active" for item in sessions)

    deleted = client.delete(f"/api/v1/chat/sessions/{first_thread_id}", headers=_headers())

    assert deleted.status_code == 204

    listed_after_delete = client.get("/api/v1/chat/sessions", headers=_headers())

    assert listed_after_delete.status_code == 200
    remaining_thread_ids = {item["thread_id"] for item in listed_after_delete.json()["sessions"]}
    assert first_thread_id not in remaining_thread_ids
    assert second_thread_id in remaining_thread_ids

    deleted_messages = client.get(
        f"/api/v1/chat/sessions/{first_thread_id}/messages",
        headers=_headers(),
    )
    assert deleted_messages.status_code == 404
