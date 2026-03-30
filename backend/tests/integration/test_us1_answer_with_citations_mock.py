from fastapi.testclient import TestClient

from app.tools.mcp_remote_adapter import WEB_RESEARCH_ADAPTER
from main import app


def _headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-us1-integration",
        "X-User-Id": "user-us1",
        "X-Role": "user",
    }


def test_us1_answer_with_citations_mock(monkeypatch) -> None:
    async def fake_web_research(*, query: str, trace_id: str, run_id: str, mcp_servers):
        del trace_id, run_id, mcp_servers
        return {
            "tool_name": "web_research",
            "tool_source": "mock",
            "items": [
                {
                    "title": "Mock Source",
                    "source_ref": "mock://us1/source-1",
                    "snippet": f"mock snippet for {query}",
                }
            ],
            "raw": {"mock": True},
        }

    monkeypatch.setattr(WEB_RESEARCH_ADAPTER, "web_research", fake_web_research)

    client = TestClient(app)
    create_session = client.post("/api/v1/chat/sessions", headers=_headers(), json={"title": "US1 integration"})
    assert create_session.status_code == 201
    thread_id = create_session.json()["thread_id"]

    create_run = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs",
        headers=_headers(),
        json={"message": "请总结方案并给出来源", "idempotency_key": "idem-us1-int"},
    )
    assert create_run.status_code == 202
    run_id = create_run.json()["run_id"]

    status = client.get(f"/api/v1/chat/sessions/{thread_id}/runs/{run_id}", headers=_headers())
    assert status.status_code == 200
    payload = status.json()

    assert payload["status"] == "completed"
    assert payload["current_step_seq"] >= 3
    assert payload["final_answer"]
    assert isinstance(payload["citations"], list)
    assert len(payload["citations"]) >= 1
    assert payload["citations"][0]["source_ref"].startswith("mock://")
