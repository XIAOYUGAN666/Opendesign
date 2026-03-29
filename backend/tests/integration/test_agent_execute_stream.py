import time

from fastapi.testclient import TestClient

from main import app


def test_execute_and_status_flow():
    client = TestClient(app)
    execute = client.post(
        "/api/agent/execute",
        headers={
            "Authorization": "Bearer dev-local-key",
            "X-Tenant-Id": "demo-tenant",
            "X-Client-Id": "web-console",
            "X-User-Id": "web-console",
        },
        json={"input_prompt": "给我一个施工校核计划", "model_profile": "openai:gpt-4.1-mini"},
    )
    assert execute.status_code == 200
    task_id = execute.json()["task_id"]

    deadline = time.time() + 10
    latest = None
    while time.time() < deadline:
        resp = client.get(
            f"/api/agent/{task_id}/status",
            headers={
                "Authorization": "Bearer dev-local-key",
                "X-Tenant-Id": "demo-tenant",
                "X-Client-Id": "web-console",
            "X-User-Id": "web-console",
            },
        )
        assert resp.status_code == 200
        latest = resp.json()
        if latest["status"] in {"completed", "failed"}:
            break
        time.sleep(0.2)

    assert latest is not None
    assert latest["status"] in {"completed", "failed"}


