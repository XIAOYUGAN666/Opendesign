import asyncio

from fastapi.testclient import TestClient

from main import app
from app.state.task_repository import TASK_REPOSITORY


def test_retry_conflict_when_retry_in_progress(monkeypatch):
    client = TestClient(app)
    execute = client.post(
        "/api/agent/execute",
        headers={
            "Authorization": "Bearer dev-local-key",
            "X-Tenant-Id": "demo-tenant",
            "X-Client-Id": "web-console",
            "X-User-Id": "web-console",
        },
        json={"input_prompt": "触发失败并并发重试", "model_profile": "unknown:model"},
    )
    assert execute.status_code == 200
    task_id = execute.json()["task_id"]

    # 先占用 retry 锁，模拟“已有重试进行中”。
    locked = asyncio.run(TASK_REPOSITORY.start_retry(task_id))
    assert locked is True

    second_retry = client.post(
        f"/api/agent/{task_id}/retry",
        headers={
            "Authorization": "Bearer dev-local-key",
            "X-Tenant-Id": "demo-tenant",
            "X-Client-Id": "web-console",
            "X-User-Id": "web-console",
        },
    )
    assert second_retry.status_code == 409
    assert second_retry.json()["detail"]["code"] == "RETRY_IN_PROGRESS"


