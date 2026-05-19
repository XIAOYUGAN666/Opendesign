import asyncio

from fastapi.testclient import TestClient

from app.state.run_state_store import RUN_STATE_STORE, RunRecord
from main import app


def _headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-cancel-contract",
        "X-User-Id": "user-cancel-contract",
        "X-Role": "user",
    }


def test_chat_run_cancel_contract() -> None:
    client = TestClient(app)
    create_session = client.post(
        "/api/v1/chat/sessions",
        headers=_headers(),
        json={"title": "cancel contract"},
    )
    assert create_session.status_code == 201
    thread_id = create_session.json()["thread_id"]

    run_id = "run_cancel_contract"
    trace_id = "trace_cancel_contract"
    asyncio.run(
        RUN_STATE_STORE.upsert_run(
            RunRecord(
                run_id=run_id,
                thread_id=thread_id,
                status="running",
                trace_id=trace_id,
                last_user_message="需要取消的运行",
            )
        )
    )

    cancelled = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs/{run_id}/cancel",
        headers=_headers(),
    )
    assert cancelled.status_code == 202
    payload = cancelled.json()
    assert payload["run_id"] == run_id
    assert payload["status"] == "cancelled"
    assert payload["trace_id"] == trace_id

    status = client.get(f"/api/v1/chat/sessions/{thread_id}/runs/{run_id}", headers=_headers())
    assert status.status_code == 200
    assert status.json()["status"] == "cancelled"

    with client.websocket_connect(
        f"/ws/v1/chat/threads/{thread_id}?run_id={run_id}&token=dev-local-key&last_event_seq=0",
        headers={
            "X-Tenant-Id": "demo-tenant",
            "X-Client-Id": "web-console-cancel-contract",
            "X-User-Id": "user-cancel-contract",
            "X-Role": "user",
        },
    ) as ws:
        ack = ws.receive_json()
        assert ack["event_type"] == "resume_ack"
        events = [ws.receive_json() for _ in range(int(ack["payload"]["replay_count"]))]

    assert any(item["event_type"] == "cancel_ack" for item in events)
