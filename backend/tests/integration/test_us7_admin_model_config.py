from fastapi.testclient import TestClient

from app.telemetry.audit import AUDIT_LOGGER
from main import app


def _admin_headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "admin-console-us7-int",
        "X-User-Id": "admin-us7-int",
        "X-Role": "admin",
    }


def _user_headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-us7-int",
        "X-User-Id": "user-us7-int",
        "X-Role": "user",
    }


def test_us7_admin_model_config(monkeypatch) -> None:
    del monkeypatch
    AUDIT_LOGGER.reset_for_tests()
    client = TestClient(app)

    # user cannot access admin config APIs
    forbidden = client.get("/api/v1/admin/model-configs", headers=_user_headers())
    assert forbidden.status_code == 403

    create = client.post(
        "/api/v1/admin/model-configs",
        headers=_admin_headers(),
        json={
            "name": "anthropic-fast",
            "provider": "anthropic",
            "model_name": "claude-3-5-sonnet",
            "timeout_seconds": 75,
            "status": "enabled",
        },
    )
    assert create.status_code == 201
    mc_id = create.json()["model_config_id"]

    patch = client.patch(
        f"/api/v1/admin/model-configs/{mc_id}",
        headers=_admin_headers(),
        json={"model_name": "claude-3-7-sonnet", "timeout_seconds": 80},
    )
    assert patch.status_code == 200
    assert patch.json()["model_name"] == "claude-3-7-sonnet"

    disable = client.post(f"/api/v1/admin/model-configs/{mc_id}/disable", headers=_admin_headers())
    assert disable.status_code == 200
    assert disable.json()["status"] == "disabled"

    records = AUDIT_LOGGER.query(actor_id="admin-us7-int", target_type="model_config", limit=20)
    actions = [item["action"] for item in records]
    assert "model_config.create" in actions
    assert "model_config.update" in actions
    assert "model_config.disable" in actions
