from fastapi.testclient import TestClient

from main import app


def test_retry_contract_for_failed_task():
    client = TestClient(app)
    client_id = "web-console-retry-contract"

    # 使用未知 provider 触发失败，确保进入可重试状态。
    execute = client.post(
        "/api/agent/execute",
        headers={
            "Authorization": "Bearer dev-local-key",
            "X-Tenant-Id": "demo-tenant",
            "X-Client-Id": client_id,
            "X-User-Id": "web-console",
        },
        json={"input_prompt": "触发失败后重试", "model_profile": "unknown:model"},
    )
    assert execute.status_code == 200
    task_id = execute.json()["task_id"]

    retry_resp = client.post(
        f"/api/agent/{task_id}/retry",
        headers={
            "Authorization": "Bearer dev-local-key",
            "X-Tenant-Id": "demo-tenant",
            "X-Client-Id": client_id,
            "X-User-Id": "web-console",
        },
    )

    # 允许同步模式直接完成为 completed/failed，或先进入 retrying。
    assert retry_resp.status_code == 200
    payload = retry_resp.json()
    assert payload["task_id"] == task_id
    assert payload["status"] in {"retrying", "running", "completed", "failed"}
    assert payload["retry_count"] >= 1


