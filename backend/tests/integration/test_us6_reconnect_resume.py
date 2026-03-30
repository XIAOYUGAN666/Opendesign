from fastapi.testclient import TestClient
from app.tools.mcp_remote_adapter import WEB_RESEARCH_ADAPTER
from main import app


def test_us6_reconnect_resume(monkeypatch) -> None:
    async def fake_web_research(*, query: str, trace_id: str, run_id: str, mcp_servers):
        del trace_id, run_id, mcp_servers
        return {
            "tool_name": "web_research",
            "tool_source": "mock",
            "items": [{"source_ref": "mock://us6/reconnect", "snippet": query}],
            "raw": {},
        }

    monkeypatch.setattr(WEB_RESEARCH_ADAPTER, "web_research", fake_web_research)

    client = TestClient(app)
    headers = {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-us6-int",
        "X-User-Id": "user-us6-int",
        "X-Role": "user",
    }

    session_resp = client.post("/api/v1/chat/sessions", headers=headers, json={"title": "US6 integration"})
    assert session_resp.status_code == 201
    thread_id = session_resp.json()["thread_id"]

    run_resp = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs",
        headers=headers,
        json={"message": "验证断线续传", "idempotency_key": "idem-us6-int"},
    )
    assert run_resp.status_code == 202
    run_id = run_resp.json()["run_id"]

    def _drain(last_event_seq: int) -> list[dict]:
        events: list[dict] = []
        with client.websocket_connect(
            f"/ws/v1/chat/threads/{thread_id}"
            f"?run_id={run_id}"
            f"&token=dev-local-key"
            f"&tenant_id=demo-tenant"
            f"&client_id=web-console-us6-int"
            f"&user_id=user-us6-int"
            f"&last_event_seq={last_event_seq}"
        ) as ws:
            ack = ws.receive_json()
            events.append(ack)
            replay_count = int(ack.get("payload", {}).get("replay_count", 0))
            for _ in range(replay_count):
                events.append(ws.receive_json())
        return events

    first_batch = _drain(0)
    assert first_batch
    assert first_batch[0]["event_type"] == "resume_ack"

    replayed = [item for item in first_batch if item.get("event_type") != "resume_ack"]
    assert replayed
    max_seq = max(int(item.get("event_seq", 0)) for item in replayed)

    terminal_events_1 = [
        item
        for item in replayed
        if item.get("event_type") in {"final.answer", "task.failed", "error", "cancel_ack"}
    ]
    assert len(terminal_events_1) == 1

    second_batch = _drain(max_seq - 1)
    assert second_batch[0]["event_type"] == "resume_ack"
    assert second_batch[0]["payload"]["last_event_seq"] == max_seq - 1

    replayed_second = [item for item in second_batch if item.get("event_type") != "resume_ack"]
    terminal_events_2 = [
        item
        for item in replayed_second
        if item.get("event_type") in {"final.answer", "task.failed", "error", "cancel_ack"}
    ]
    assert len(terminal_events_2) <= 1
