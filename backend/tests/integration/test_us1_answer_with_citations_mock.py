from fastapi.testclient import TestClient

from main import app
from tests.agent_runtime_helpers import install_fake_agent_runtime


def _headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-us1-integration",
        "X-User-Id": "user-us1",
        "X-Role": "user",
    }


def test_us1_answer_with_citations_mock(monkeypatch) -> None:
    install_fake_agent_runtime(monkeypatch)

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
