"""E2E-005-REAL-CHAIN: 真实工具链路端到端验收。"""

from __future__ import annotations

import os
import time

import pytest
from fastapi.testclient import TestClient

from main import app


pytestmark = pytest.mark.skipif(
    os.getenv("E2E_REAL_TOOLS", "0").strip() != "1",
    reason="需要真实 MCP/模型依赖，默认跳过",
)


def _headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-e2e-real",
        "X-User-Id": "user-e2e-real",
        "X-Role": "user",
    }


def test_full_chain_real_tools() -> None:
    client = TestClient(app)

    create_session = client.post(
        "/api/v1/chat/sessions",
        headers=_headers(),
        json={"title": "E2E real full chain"},
    )
    assert create_session.status_code == 201
    thread_id = create_session.json()["thread_id"]

    create_run = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs",
        headers=_headers(),
        json={"message": "请基于真实工具给出建筑方案综述并附来源", "idempotency_key": "idem-e2e-real"},
    )
    assert create_run.status_code == 202
    run_id = create_run.json()["run_id"]

    deadline = time.time() + 60
    latest = None
    while time.time() < deadline:
        status = client.get(f"/api/v1/chat/sessions/{thread_id}/runs/{run_id}", headers=_headers())
        assert status.status_code == 200
        latest = status.json()
        if latest["status"] in {"completed", "failed_retryable", "failed_terminal", "cancelled"}:
            break
        time.sleep(0.25)

    assert latest is not None
    assert latest["status"] == "completed"
    assert isinstance(latest.get("final_answer"), str) and latest["final_answer"].strip()
    assert isinstance(latest.get("citations"), list)

    with client.websocket_connect(
        f"/ws/v1/chat/threads/{thread_id}"
        f"?run_id={run_id}"
        f"&token=dev-local-key"
        f"&tenant_id=demo-tenant"
        f"&client_id=web-console-e2e-real"
        f"&user_id=user-e2e-real"
        f"&last_event_seq=0"
    ) as ws:
        first = ws.receive_json()
        assert first["event_type"] == "resume_ack"
        replay_count = int(first.get("payload", {}).get("replay_count", 0))
        events = [ws.receive_json() for _ in range(replay_count)]

    event_types = [event.get("event_type") for event in events]
    assert "task.started" in event_types
    assert "step.progress" in event_types
    assert "final.answer" in event_types
