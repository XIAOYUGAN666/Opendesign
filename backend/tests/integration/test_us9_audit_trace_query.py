from fastapi.testclient import TestClient

from app.telemetry.audit import AUDIT_LOGGER
from app.tools.mcp_remote_adapter import WEB_RESEARCH_ADAPTER
from main import app


def _admin_headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "admin-console-us9-int",
        "X-User-Id": "admin-us9-int",
        "X-Role": "admin",
    }


def _user_headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-us9-int",
        "X-User-Id": "user-us9-int",
        "X-Role": "user",
    }


def test_us9_audit_trace_query(monkeypatch) -> None:
    AUDIT_LOGGER.reset_for_tests()

    async def flaky_web_research(*, query: str, trace_id: str, run_id: str, mcp_servers):
        del query, trace_id, run_id, mcp_servers
        raise TimeoutError("us9 transient timeout")

    monkeypatch.setattr(WEB_RESEARCH_ADAPTER, "web_research", flaky_web_research)

    client = TestClient(app)

    config_create = client.post(
        "/api/v1/admin/model-configs",
        headers=_admin_headers(),
        json={
            "name": "audit-trace",
            "provider": "openai",
            "model_name": "gpt-5-nano",
            "timeout_seconds": 60,
            "status": "enabled",
        },
    )
    assert config_create.status_code == 201

    session_resp = client.post("/api/v1/chat/sessions", headers=_user_headers(), json={"title": "US9 audit"})
    assert session_resp.status_code == 201
    thread_id = session_resp.json()["thread_id"]

    run_resp = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs",
        headers=_user_headers(),
        json={"message": "触发超时错误", "idempotency_key": "idem-us9-run"},
    )
    assert run_resp.status_code == 202
    run_id = run_resp.json()["run_id"]

    run_status = client.get(f"/api/v1/chat/sessions/{thread_id}/runs/{run_id}", headers=_user_headers())
    assert run_status.status_code == 200
    assert run_status.json()["status"] == "failed_retryable"
    trace_id = run_status.json()["trace_id"]

    by_thread = client.get(
        "/api/v1/admin/audits",
        headers=_admin_headers(),
        params={"thread_id": thread_id, "limit": 50},
    )
    assert by_thread.status_code == 200
    thread_items = by_thread.json()["items"]
    assert any(item["action"] == "chat.run.failed" and item.get("run_id") == run_id for item in thread_items)

    by_trace = client.get(
        "/api/v1/admin/audits",
        headers=_admin_headers(),
        params={"trace_id": trace_id, "tool_name": "web_research", "limit": 50},
    )
    assert by_trace.status_code == 200
    trace_items = by_trace.json()["items"]
    assert trace_items
    assert all(item.get("trace_id") == trace_id for item in trace_items)

    by_model_config = client.get(
        "/api/v1/admin/audits",
        headers=_admin_headers(),
        params={"target_type": "model_config", "limit": 50},
    )
    assert by_model_config.status_code == 200
    model_items = by_model_config.json()["items"]
    assert any(item["action"] == "model_config.create" for item in model_items)
