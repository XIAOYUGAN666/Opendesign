from fastapi.testclient import TestClient

from app.tools.mcp_remote_adapter import WEB_RESEARCH_ADAPTER
from main import app


def _headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-us5-int",
        "X-User-Id": "user-us5-int",
        "X-Role": "user",
    }


def test_us5_retry_policy_mock(monkeypatch) -> None:
    call_count = {"count": 0}

    async def flaky_web_research(*, query: str, trace_id: str, run_id: str, mcp_servers):
        del query, trace_id, run_id, mcp_servers
        call_count["count"] += 1
        if call_count["count"] <= 2:
            raise TimeoutError("transient timeout")
        return {
            "tool_name": "web_research",
            "tool_source": "mock",
            "items": [{"source_ref": "mock://us5/policy", "snippet": "final success"}],
            "raw": {},
        }

    monkeypatch.setattr(WEB_RESEARCH_ADAPTER, "web_research", flaky_web_research)

    client = TestClient(app)
    create_session = client.post("/api/v1/chat/sessions", headers=_headers(), json={"title": "US5 integration"})
    assert create_session.status_code == 201
    thread_id = create_session.json()["thread_id"]

    create_run = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs",
        headers=_headers(),
        json={"message": "第一次故障", "idempotency_key": "idem-us5-int-run"},
    )
    assert create_run.status_code == 202
    run_id = create_run.json()["run_id"]

    status1 = client.get(f"/api/v1/chat/sessions/{thread_id}/runs/{run_id}", headers=_headers())
    assert status1.status_code == 200
    assert status1.json()["status"] == "failed_retryable"

    retry1 = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs/{run_id}/retry",
        headers=_headers(),
        json={"mode": "same_input", "idempotency_key": "idem-us5-int-retry-1"},
    )
    assert retry1.status_code == 202

    status2 = client.get(f"/api/v1/chat/sessions/{thread_id}/runs/{run_id}", headers=_headers())
    assert status2.status_code == 200
    assert status2.json()["status"] in {"failed_retryable", "failed_terminal", "completed", "running"}

    retry2 = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs/{run_id}/retry",
        headers=_headers(),
        json={"mode": "rewrite_input", "message": "第二次重试改写输入", "idempotency_key": "idem-us5-int-retry-2"},
    )
    assert retry2.status_code == 202

    final_status = client.get(f"/api/v1/chat/sessions/{thread_id}/runs/{run_id}", headers=_headers())
    assert final_status.status_code == 200
    payload = final_status.json()
    assert payload["retry_count"] >= 2
    assert payload["status"] == "completed"
    assert payload["final_answer"]
