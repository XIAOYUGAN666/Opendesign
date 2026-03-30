from fastapi.testclient import TestClient

from app.tools.mcp_remote_adapter import WEB_RESEARCH_ADAPTER
from main import app


def test_ws_resume_contract(monkeypatch) -> None:
    async def fake_web_research(*, query: str, trace_id: str, run_id: str, mcp_servers):
        del trace_id, run_id, mcp_servers
        return {
            "tool_name": "web_research",
            "tool_source": "mock",
            "items": [{"source_ref": "mock://us6/contract", "snippet": query}],
            "raw": {},
        }

    monkeypatch.setattr(WEB_RESEARCH_ADAPTER, "web_research", fake_web_research)

    client = TestClient(app)
    headers = {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-us6-contract",
        "X-User-Id": "user-us6-contract",
        "X-Role": "user",
    }

    session_resp = client.post("/api/v1/chat/sessions", headers=headers, json={"title": "US6 contract"})
    assert session_resp.status_code == 201
    thread_id = session_resp.json()["thread_id"]

    run_resp = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs",
        headers=headers,
        json={"message": "生成可恢复事件流", "idempotency_key": "idem-us6-contract"},
    )
    assert run_resp.status_code == 202
    run_id = run_resp.json()["run_id"]

    with client.websocket_connect(
        f"/ws/v1/chat/threads/{thread_id}"
        f"?run_id={run_id}"
        f"&token=dev-local-key"
        f"&tenant_id=demo-tenant"
        f"&client_id=web-console-us6-contract"
        f"&user_id=user-us6-contract"
        f"&last_event_seq=0"
    ) as ws:
        ack = ws.receive_json()

    assert ack["event_type"] == "resume_ack"
    assert ack["thread_id"] == thread_id
    assert ack["run_id"] == run_id
    assert ack["payload"]["last_event_seq"] == 0
    assert isinstance(ack["payload"]["replay_count"], int)
