from fastapi.testclient import TestClient

from main import app


def _admin_headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "admin-console-us7-contract",
        "X-User-Id": "admin-us7-contract",
        "X-Role": "admin",
    }


def test_admin_model_config_contract() -> None:
    client = TestClient(app)

    create = client.post(
        "/api/v1/admin/model-configs",
        headers=_admin_headers(),
        json={
            "name": "openai-default",
            "provider": "openai",
            "model_name": "gpt-5-nano",
            "timeout_seconds": 60,
            "status": "enabled",
        },
    )
    assert create.status_code == 201
    created = create.json()
    assert created["model_config_id"].startswith("mc_")
    assert created["name"] == "openai-default"
    assert created["status"] == "enabled"

    list_resp = client.get("/api/v1/admin/model-configs", headers=_admin_headers())
    assert list_resp.status_code == 200
    payload = list_resp.json()
    assert isinstance(payload["items"], list)
    assert any(item["model_config_id"] == created["model_config_id"] for item in payload["items"])

    updated = client.patch(
        f"/api/v1/admin/model-configs/{created['model_config_id']}",
        headers=_admin_headers(),
        json={"timeout_seconds": 90},
    )
    assert updated.status_code == 200
    assert updated.json()["timeout_seconds"] == 90

    disabled = client.post(
        f"/api/v1/admin/model-configs/{created['model_config_id']}/disable",
        headers=_admin_headers(),
    )
    assert disabled.status_code == 200
    assert disabled.json()["status"] == "disabled"

    enabled = client.post(
        f"/api/v1/admin/model-configs/{created['model_config_id']}/enable",
        headers=_admin_headers(),
    )
    assert enabled.status_code == 200
    assert enabled.json()["status"] == "enabled"
