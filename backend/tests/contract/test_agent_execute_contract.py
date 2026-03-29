from fastapi.testclient import TestClient

from main import app


def test_execute_contract_returns_task_metadata():
    client = TestClient(app)
    response = client.post(
        "/api/agent/execute",
        headers={
            "Authorization": "Bearer dev-local-key",
            "X-Tenant-Id": "demo-tenant",
            "X-Client-Id": "web-console",
            "X-User-Id": "web-console",
        },
        json={
            "input_prompt": "请给我一个结构计算流程",
            "model_profile": "openai:gpt-4.1-mini",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["task_id"].startswith("task_")
    assert payload["status"] == "queued"
    assert "trace_id" in payload and payload["trace_id"]
    assert "run_id" in payload and payload["run_id"]


