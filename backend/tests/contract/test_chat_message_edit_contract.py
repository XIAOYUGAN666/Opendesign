from fastapi.testclient import TestClient

from app.state.run_state_store import RUN_STATE_STORE
from main import app


def _headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-us3-contract",
        "X-User-Id": "user-us3-contract",
        "X-Role": "user",
    }


def test_chat_message_edit_contract() -> None:
    client = TestClient(app)

    create_session = client.post("/api/v1/chat/sessions", headers=_headers(), json={"title": "US3 contract"})
    assert create_session.status_code == 201
    thread_id = create_session.json()["thread_id"]

    run_create = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs",
        headers=_headers(),
        json={"message": "原始问题", "idempotency_key": "idem-us3-contract-run"},
    )
    assert run_create.status_code == 202

    messages = client.get(f"/api/v1/chat/sessions/{thread_id}/runs/{run_create.json()['run_id']}", headers=_headers())
    assert messages.status_code == 200

    thread_messages = client.get(f"/api/v1/chat/sessions/{thread_id}/messages", headers=_headers())
    assert thread_messages.status_code == 200
    user_message_id = next(item["message_id"] for item in thread_messages.json()["items"] if item["role"] == "user")

    edit_response = client.put(
        f"/api/v1/chat/sessions/{thread_id}/messages/{user_message_id}",
        headers=_headers(),
        json={"content": "编辑后的问题", "idempotency_key": "idem-us3-contract-edit"},
    )

    assert edit_response.status_code == 202
    payload = edit_response.json()
    assert payload["run_id"].startswith("run_")
    assert payload["status"] == "queued"
    assert payload["trace_id"]
    assert payload["message"]["thread_id"] == thread_id
    assert payload["message"]["content"] == "编辑后的问题"
    assert payload["message"]["version"] >= 2
    assert payload["message"]["edited_from_message_id"]


def test_chat_message_edit_contract_validation_error() -> None:
    client = TestClient(app)

    create_session = client.post("/api/v1/chat/sessions", headers=_headers(), json={"title": "US3 validation"})
    assert create_session.status_code == 201
    thread_id = create_session.json()["thread_id"]

    run_create = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs",
        headers=_headers(),
        json={"message": "原始问题", "idempotency_key": "idem-us3-contract-run-2"},
    )
    assert run_create.status_code == 202

    thread_messages = client.get(f"/api/v1/chat/sessions/{thread_id}/messages", headers=_headers())
    assert thread_messages.status_code == 200
    user_message_id = next(item["message_id"] for item in thread_messages.json()["items"] if item["role"] == "user")

    bad_response = client.put(
        f"/api/v1/chat/sessions/{thread_id}/messages/{user_message_id}",
        headers=_headers(),
        json={"content": "   ", "idempotency_key": "idem-us3-contract-edit-2"},
    )
    assert bad_response.status_code == 422


# keep explicit reference for static analysis in this file
_ = RUN_STATE_STORE
