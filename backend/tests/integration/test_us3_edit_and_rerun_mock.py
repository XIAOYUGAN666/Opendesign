from fastapi.testclient import TestClient

from app.state.run_state_store import RUN_STATE_STORE
from app.tools.mcp_remote_adapter import WEB_RESEARCH_ADAPTER
from main import app


def _headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-us3",
        "X-User-Id": "user-us3",
        "X-Role": "user",
    }


def test_us3_edit_and_rerun_mock(monkeypatch) -> None:
    async def fake_web_research(*, query: str, trace_id: str, run_id: str, mcp_servers):
        del trace_id, run_id, mcp_servers
        return {
            "tool_name": "web_research",
            "tool_source": "mock",
            "items": [
                {
                    "title": "Edit Rerun Source",
                    "source_ref": "mock://us3/edit-rerun",
                    "snippet": query,
                }
            ],
            "raw": {"query": query},
        }

    monkeypatch.setattr(WEB_RESEARCH_ADAPTER, "web_research", fake_web_research)

    client = TestClient(app)
    create_session = client.post("/api/v1/chat/sessions", headers=_headers(), json={"title": "US3 edit rerun"})
    assert create_session.status_code == 201
    thread_id = create_session.json()["thread_id"]

    run_create = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs",
        headers=_headers(),
        json={"message": "第一版：请给出方案", "idempotency_key": "idem-us3-1"},
    )
    assert run_create.status_code == 202
    run_id_v1 = run_create.json()["run_id"]

    run_status_v1 = client.get(f"/api/v1/chat/sessions/{thread_id}/runs/{run_id_v1}", headers=_headers())
    assert run_status_v1.status_code == 200
    assert run_status_v1.json()["status"] == "completed"
    assert "第一版" in (run_status_v1.json().get("final_answer") or "")

    thread_messages = client.get(f"/api/v1/chat/sessions/{thread_id}/messages", headers=_headers())
    assert thread_messages.status_code == 200
    first_user_message = next(item for item in thread_messages.json()["items"] if item["role"] == "user")

    edit_response = client.put(
        f"/api/v1/chat/sessions/{thread_id}/messages/{first_user_message['message_id']}",
        headers=_headers(),
        json={"content": "第二版：在原方案上补充荷载校核", "idempotency_key": "idem-us3-edit-1"},
    )
    assert edit_response.status_code == 202
    edited_payload = edit_response.json()

    run_id_v2 = edited_payload["run_id"]
    run_status_v2 = client.get(f"/api/v1/chat/sessions/{thread_id}/runs/{run_id_v2}", headers=_headers())
    assert run_status_v2.status_code == 200

    payload_v2 = run_status_v2.json()
    assert payload_v2["status"] == "completed"
    assert payload_v2["current_step_seq"] >= 3
    assert "第二版" in (payload_v2.get("final_answer") or "")

    messages_after_edit = client.get(f"/api/v1/chat/sessions/{thread_id}/messages", headers=_headers())
    assert messages_after_edit.status_code == 200
    edited_message = edited_payload["message"]

    related = [
        item
        for item in messages_after_edit.json()["items"]
        if item.get("origin_message_id") == edited_message["origin_message_id"]
        or item["message_id"] == edited_message["origin_message_id"]
    ]
    versions = sorted(item["version"] for item in related)
    assert versions[0] == 1
    assert versions[-1] >= 2
    assert edited_message["edited_from_message_id"]

    # 原 run 仍可追溯
    run_status_v1_again = client.get(f"/api/v1/chat/sessions/{thread_id}/runs/{run_id_v1}", headers=_headers())
    assert run_status_v1_again.status_code == 200
    assert run_status_v1_again.json()["final_answer"] == run_status_v1.json()["final_answer"]

    # ensure global store symbol is imported for execution path visibility
    _ = RUN_STATE_STORE
