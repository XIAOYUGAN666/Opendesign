import time

from fastapi.testclient import TestClient

from main import app


def test_retry_resume_from_failed_task():
    client = TestClient(app)

    execute = client.post(
        "/api/agent/execute",
        headers={
            "Authorization": "Bearer dev-local-key",
            "X-Tenant-Id": "demo-tenant",
            "X-Client-Id": "web-console",
            "X-User-Id": "web-console",
        },
        json={"input_prompt": "请触发失败", "model_profile": "unknown:model"},
    )
    assert execute.status_code == 200
    task_id = execute.json()["task_id"]

    status_failed = client.get(
        f"/api/agent/{task_id}/status",
        headers={
            "Authorization": "Bearer dev-local-key",
            "X-Tenant-Id": "demo-tenant",
            "X-Client-Id": "web-console",
            "X-User-Id": "web-console",
        },
    )
    assert status_failed.status_code == 200
    assert status_failed.json()["status"] == "failed"

    retry_resp = client.post(
        f"/api/agent/{task_id}/retry",
        headers={
            "Authorization": "Bearer dev-local-key",
            "X-Tenant-Id": "demo-tenant",
            "X-Client-Id": "web-console",
            "X-User-Id": "web-console",
        },
    )
    assert retry_resp.status_code == 200

    deadline = time.time() + 10
    latest = None
    while time.time() < deadline:
        latest_resp = client.get(
            f"/api/agent/{task_id}/status",
            headers={
                "Authorization": "Bearer dev-local-key",
                "X-Tenant-Id": "demo-tenant",
                "X-Client-Id": "web-console",
            "X-User-Id": "web-console",
            },
        )
        assert latest_resp.status_code == 200
        latest = latest_resp.json()
        if latest["status"] in {"completed", "failed"}:
            break
        time.sleep(0.2)

    assert latest is not None
    assert latest["retry_count"] >= 1
    assert latest["status"] in {"completed", "failed"}


