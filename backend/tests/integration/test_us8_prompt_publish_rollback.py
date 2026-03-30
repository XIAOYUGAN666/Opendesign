from fastapi.testclient import TestClient

from app.tools.mcp_remote_adapter import WEB_RESEARCH_ADAPTER
from main import app


def _admin_headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "admin-console-us8-int",
        "X-User-Id": "admin-us8-int",
        "X-Role": "admin",
    }


def _user_headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-us8-int",
        "X-User-Id": "user-us8-int",
        "X-Role": "user",
    }


def test_us8_prompt_publish_rollback(monkeypatch) -> None:
    async def fake_web_research(*, query: str, trace_id: str, run_id: str, mcp_servers):
        del trace_id, run_id, mcp_servers
        return {
            "tool_name": "web_research",
            "tool_source": "mock",
            "items": [{"source_ref": "mock://us8/prompt", "snippet": query}],
            "raw": {"query": query},
        }

    monkeypatch.setattr(WEB_RESEARCH_ADAPTER, "web_research", fake_web_research)

    client = TestClient(app)

    create_v1 = client.post(
        "/api/v1/admin/prompt-versions",
        headers=_admin_headers(),
        json={"prompt_key": "chat.default", "content": "prompt-v1"},
    )
    assert create_v1.status_code == 201
    v1 = create_v1.json()["version"]

    publish_v1 = client.post(
        "/api/v1/admin/prompt-versions/chat.default/publish",
        headers=_admin_headers(),
        json={"version": v1},
    )
    assert publish_v1.status_code == 200

    create_session = client.post("/api/v1/chat/sessions", headers=_user_headers(), json={"title": "US8 prompt"})
    assert create_session.status_code == 201
    thread_id = create_session.json()["thread_id"]

    run_v1 = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs",
        headers=_user_headers(),
        json={"message": "请执行一次", "idempotency_key": "idem-us8-v1"},
    )
    assert run_v1.status_code == 202
    run1_status = client.get(
        f"/api/v1/chat/sessions/{thread_id}/runs/{run_v1.json()['run_id']}",
        headers=_user_headers(),
    )
    assert run1_status.status_code == 200
    assert "prompt-v1" in (run1_status.json().get("final_answer") or "")

    create_v2 = client.post(
        "/api/v1/admin/prompt-versions",
        headers=_admin_headers(),
        json={"prompt_key": "chat.default", "content": "prompt-v2"},
    )
    assert create_v2.status_code == 201
    v2 = create_v2.json()["version"]

    publish_v2 = client.post(
        "/api/v1/admin/prompt-versions/chat.default/publish",
        headers=_admin_headers(),
        json={"version": v2},
    )
    assert publish_v2.status_code == 200

    run_v2 = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs",
        headers=_user_headers(),
        json={"message": "再次执行", "idempotency_key": "idem-us8-v2"},
    )
    assert run_v2.status_code == 202
    run2_status = client.get(
        f"/api/v1/chat/sessions/{thread_id}/runs/{run_v2.json()['run_id']}",
        headers=_user_headers(),
    )
    assert run2_status.status_code == 200
    assert "prompt-v2" in (run2_status.json().get("final_answer") or "")

    rollback = client.post(
        "/api/v1/admin/prompt-versions/chat.default/rollback",
        headers=_admin_headers(),
        json={"target_version": v1, "reason": "恢复稳定版本"},
    )
    assert rollback.status_code == 200

    run_after_rollback = client.post(
        f"/api/v1/chat/sessions/{thread_id}/runs",
        headers=_user_headers(),
        json={"message": "回滚后再次执行", "idempotency_key": "idem-us8-v1-after-rollback"},
    )
    assert run_after_rollback.status_code == 202
    run3_status = client.get(
        f"/api/v1/chat/sessions/{thread_id}/runs/{run_after_rollback.json()['run_id']}",
        headers=_user_headers(),
    )
    assert run3_status.status_code == 200
    assert "prompt-v1" in (run3_status.json().get("final_answer") or "")
