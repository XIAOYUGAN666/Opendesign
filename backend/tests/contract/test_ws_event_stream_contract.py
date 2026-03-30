from fastapi.testclient import TestClient

from app.tools.mcp_remote_adapter import WEB_RESEARCH_ADAPTER
from main import app


def _headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-us4-contract",
        "X-User-Id": "user-us4-contract",
        "X-Role": "user",
    }


def test_ws_event_stream_contract(monkeypatch) -> None:
    async def fake_web_research(*, query: str, trace_id: str, run_id: str, mcp_servers):
        del trace_id, run_id, mcp_servers
        return {
            "tool_name": "web_research",
            "tool_source": "mock",
            "items": [
                {
                    "source_ref": "mock://us4/stream",
                    "snippet": query,
                }
            ],
            "raw": {"query": query},
        }

    monkeypatch.setattr(WEB_RESEARCH_ADAPTER, "web_research", fake_web_research)

    client = TestClient(app)
    create_session = client.post("/api/v1/chat/sessions", headers=_headers(), json={"title": "US4 ws contract"})
    assert create_session.status_code == 201
    thread_id = create_session.json()["thread_id"]

    create_run = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs",
        headers=_headers(),
        json={"message": "请展示工具调用事件", "idempotency_key": "idem-us4-ws"},
    )
    assert create_run.status_code == 202
    run_id = create_run.json()["run_id"]

    with client.websocket_connect(
        f"/ws/v1/chat/threads/{thread_id}?run_id={run_id}&token=dev-local-key&last_event_seq=0",
        headers={
            "X-Tenant-Id": "demo-tenant",
            "X-Client-Id": "web-console-us4-contract",
            "X-User-Id": "user-us4-contract",
            "X-Role": "user",
        },
    ) as ws:
        event = ws.receive_json()

    assert "event_seq" in event
    assert "event_type" in event
    assert event["thread_id"] == thread_id
    assert event["run_id"] == run_id
    assert "trace_id" in event
    assert "timestamp" in event
    assert isinstance(event["payload"], dict)
    assert event["event_type"] in {
        "resume_ack",
        "task.started",
        "step.progress",
        "tool_call.started",
        "tool_call.completed",
        "tool_call.failed",
        "final.answer",
        "error",
    }
