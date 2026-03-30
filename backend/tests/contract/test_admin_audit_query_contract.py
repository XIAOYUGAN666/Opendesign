from fastapi.testclient import TestClient

from app.telemetry.audit import AUDIT_LOGGER
from main import app


def _admin_headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "admin-console-us9-contract",
        "X-User-Id": "admin-us9-contract",
        "X-Role": "admin",
    }


def test_admin_audit_query_contract() -> None:
    AUDIT_LOGGER.reset_for_tests()
    client = TestClient(app)

    create = client.post(
        "/api/v1/admin/model-configs",
        headers=_admin_headers(),
        json={
            "name": "audit-contract",
            "provider": "openai",
            "model_name": "gpt-5-nano",
            "timeout_seconds": 60,
            "status": "enabled",
        },
    )
    assert create.status_code == 201

    query = client.get(
        "/api/v1/admin/audits",
        headers=_admin_headers(),
        params={"target_type": "model_config", "limit": 20},
    )
    assert query.status_code == 200

    payload = query.json()
    assert "items" in payload
    assert "filters" in payload
    assert isinstance(payload["items"], list)
    assert payload["filters"]["target_type"] == "model_config"

    assert payload["items"]
    row = payload["items"][0]
    assert "audit_id" in row
    assert "actor_id" in row
    assert "action" in row
    assert "target_type" in row
    assert "result" in row
    assert "created_at" in row
