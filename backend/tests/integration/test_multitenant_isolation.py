from fastapi.testclient import TestClient

from main import app


def test_cross_tenant_status_access_should_be_denied(monkeypatch):
    monkeypatch.setenv("AGENT_ALLOWED_TENANT", "")
    monkeypatch.setenv("AGENT_ALLOWED_CLIENT", "")

    client = TestClient(app)

    create_resp = client.post(
        "/api/agent/execute",
        headers={
            "Authorization": "Bearer dev-local-key",
            "X-Tenant-Id": "tenant-a",
            "X-Client-Id": "client-a",
            "X-User-Id": "client-a",
        },
        json={"input_prompt": "tenant isolation", "model_profile": "unknown:model"},
    )
    assert create_resp.status_code == 200
    task_id = create_resp.json()["task_id"]

    cross_tenant_resp = client.get(
        f"/api/agent/{task_id}/status",
        headers={
            "Authorization": "Bearer dev-local-key",
            "X-Tenant-Id": "tenant-b",
            "X-Client-Id": "client-a",
            "X-User-Id": "client-a",
        },
    )
    assert cross_tenant_resp.status_code == 409
    assert cross_tenant_resp.json()["detail"]["code"] == "TENANT_SCOPE_CONFLICT"


def test_cross_client_status_access_should_be_denied(monkeypatch):
    monkeypatch.setenv("AGENT_ALLOWED_TENANT", "")
    monkeypatch.setenv("AGENT_ALLOWED_CLIENT", "")

    client = TestClient(app)

    create_resp = client.post(
        "/api/agent/execute",
        headers={
            "Authorization": "Bearer dev-local-key",
            "X-Tenant-Id": "tenant-a",
            "X-Client-Id": "client-a",
            "X-User-Id": "client-a",
        },
        json={"input_prompt": "client isolation", "model_profile": "unknown:model"},
    )
    assert create_resp.status_code == 200
    task_id = create_resp.json()["task_id"]

    cross_client_resp = client.get(
        f"/api/agent/{task_id}/status",
        headers={
            "Authorization": "Bearer dev-local-key",
            "X-Tenant-Id": "tenant-a",
            "X-Client-Id": "client-b",
            "X-User-Id": "client-b",
        },
    )
    assert cross_client_resp.status_code == 403
    assert cross_client_resp.json()["detail"]["code"] == "FORBIDDEN_SCOPE"


