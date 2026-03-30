from fastapi.testclient import TestClient

from app.tools.mcp_remote_adapter import WEB_RESEARCH_ADAPTER
from main import app


def _headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-us5-contract",
        "X-User-Id": "user-us5-contract",
        "X-Role": "user",
    }


def test_run_retry_contract_and_conflict(monkeypatch) -> None:
    call_count = {"count": 0}

    async def flaky_web_research(*, query: str, trace_id: str, run_id: str, mcp_servers):
        del query, trace_id, run_id, mcp_servers
        call_count["count"] += 1
        if call_count["count"] == 1:
            raise TimeoutError("mock timeout")
        return {
            "tool_name": "web_research",
            "tool_source": "mock",
            "items": [{"source_ref": "mock://us5/retry", "snippet": "retry success"}],
            "raw": {},
        }

    monkeypatch.setattr(WEB_RESEARCH_ADAPTER, "web_research", flaky_web_research)

    client = TestClient(app)
    create_session = client.post("/api/v1/chat/sessions", headers=_headers(), json={"title": "US5 contract"})
    assert create_session.status_code == 201
    thread_id = create_session.json()["thread_id"]

    create_run = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs",
        headers=_headers(),
        json={"message": "触发失败后重试", "idempotency_key": "idem-us5-contract-run"},
    )
    assert create_run.status_code == 202
    run_id = create_run.json()["run_id"]

    status_failed = client.get(f"/api/v1/chat/sessions/{thread_id}/runs/{run_id}", headers=_headers())
    assert status_failed.status_code == 200
    assert status_failed.json()["status"] == "failed_retryable"

    retry_resp = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs/{run_id}/retry",
        headers=_headers(),
        json={"mode": "same_input", "idempotency_key": "idem-us5-retry-1"},
    )
    assert retry_resp.status_code == 202
    retry_payload = retry_resp.json()
    assert retry_payload["run_id"] == run_id
    assert retry_payload["status"] in {"running", "completed", "failed_retryable", "failed_terminal"}
    assert retry_payload["retry_count"] >= 1

    conflict_resp = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs/{run_id}/retry",
        headers=_headers(),
        json={"mode": "same_input", "idempotency_key": "idem-us5-retry-2"},
    )
    assert conflict_resp.status_code == 409
    assert conflict_resp.json()["detail"]["code"] == "RETRY_IN_PROGRESS"
