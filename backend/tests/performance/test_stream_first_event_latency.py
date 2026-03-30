from __future__ import annotations

import time

from fastapi.testclient import TestClient

from app.tools.mcp_remote_adapter import WEB_RESEARCH_ADAPTER
from main import app


MAX_FIRST_EVENT_LATENCY_MS = 2000
MAX_RESUME_LATENCY_MS = 2000


def _headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-perf",
        "X-User-Id": "user-perf",
        "X-Role": "user",
    }


def test_stream_first_event_latency_and_resume_cost(monkeypatch) -> None:
    monkeypatch.setenv("CHAT_RUN_INLINE", "0")
    monkeypatch.setenv("AGENT_QPS_LIMIT_CLIENT", "500")
    monkeypatch.setenv("AGENT_QPS_LIMIT_TENANT", "1000")
    client_id = f"web-console-perf-{int(time.time() * 1000)}"

    async def fake_web_research(*, query: str, trace_id: str, run_id: str, mcp_servers):
        del query, trace_id, run_id, mcp_servers
        return {
            "tool_name": "web_research",
            "tool_source": "mock",
            "items": [{"source_ref": "mock://perf", "snippet": "perf"}],
            "raw": {},
        }

    monkeypatch.setattr(WEB_RESEARCH_ADAPTER, "web_research", fake_web_research)

    client = TestClient(app)
    headers = _headers()
    headers["X-Client-Id"] = client_id

    session_resp = client.post("/api/v1/chat/sessions", headers=headers, json={"title": "perf"})
    assert session_resp.status_code == 201
    thread_id = session_resp.json()["thread_id"]

    run_resp = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs",
        headers=headers,
        json={"message": "性能测试", "idempotency_key": "idem-perf"},
    )
    assert run_resp.status_code == 202
    run_id = run_resp.json()["run_id"]

    with client.websocket_connect(
        f"/ws/v1/chat/threads/{thread_id}"
        f"?run_id={run_id}"
        f"&token=dev-local-key"
        f"&tenant_id=demo-tenant"
        f"&client_id={client_id}"
        f"&user_id=user-perf"
        f"&last_event_seq=0"
    ) as ws:
        ws.receive_json()  # resume_ack

        started = time.perf_counter()
        first_event = ws.receive_json()
        first_event_latency_ms = (time.perf_counter() - started) * 1000

        events = [first_event]
        while True:
            event = ws.receive_json()
            events.append(event)
            if event.get("event_type") in {"final.answer", "task.failed", "error", "cancel_ack"}:
                break

    assert first_event_latency_ms <= MAX_FIRST_EVENT_LATENCY_MS
    last_seq = max(int(item.get("event_seq", 0)) for item in events)

    with client.websocket_connect(
        f"/ws/v1/chat/threads/{thread_id}"
        f"?run_id={run_id}"
        f"&token=dev-local-key"
        f"&tenant_id=demo-tenant"
        f"&client_id={client_id}"
        f"&user_id=user-perf"
        f"&last_event_seq={max(0, last_seq - 1)}"
    ) as ws:
        ack = ws.receive_json()
        replay_count = int(ack.get("payload", {}).get("replay_count", 0))

        started = time.perf_counter()
        replay_events = [ws.receive_json() for _ in range(replay_count)]
        resume_latency_ms = (time.perf_counter() - started) * 1000

    terminal_replayed = [
        item
        for item in replay_events
        if item.get("event_type") in {"final.answer", "task.failed", "error", "cancel_ack"}
    ]
    assert len(terminal_replayed) <= 1
    assert resume_latency_ms <= MAX_RESUME_LATENCY_MS
