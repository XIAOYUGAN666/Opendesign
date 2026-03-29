from fastapi.testclient import TestClient

from main import app


def test_status_contract_contains_required_fields():
    client = TestClient(app)
    execute = client.post(
        "/api/agent/execute",
        headers={
            "Authorization": "Bearer dev-local-key",
            "X-Tenant-Id": "demo-tenant",
            "X-Client-Id": "web-console",
            "X-User-Id": "web-console",
        },
        json={"input_prompt": "检查状态接口", "model_profile": "openai:gpt-5-nano-2025-08-07"},
    )
    assert execute.status_code == 200
    task_id = execute.json()["task_id"]

    status_resp = client.get(
        f"/api/agent/{task_id}/status",
        headers={
            "Authorization": "Bearer dev-local-key",
            "X-Tenant-Id": "demo-tenant",
            "X-Client-Id": "web-console",
            "X-User-Id": "web-console",
        },
    )
    assert status_resp.status_code == 200
    payload = status_resp.json()

    assert payload["task_id"] == task_id
    assert payload["status"] in {"pending", "running", "failed", "retrying", "completed"}
    assert isinstance(payload["current_step_index"], int)
    assert isinstance(payload["retry_count"], int)
    assert "last_updated" in payload


