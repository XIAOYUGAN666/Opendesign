from fastapi.testclient import TestClient

from app.telemetry.audit import AUDIT_LOGGER
from main import app


def _admin_headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "admin-console-us10-int",
        "X-User-Id": "admin-us10-int",
        "X-Role": "admin",
    }


def _user_headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "web-console-us10-int",
        "X-User-Id": "user-us10-int",
        "X-Role": "user",
    }


def test_us10_role_access_control() -> None:
    AUDIT_LOGGER.reset_for_tests()
    client = TestClient(app)

    user_forbidden = client.get("/api/v1/admin/model-configs", headers=_user_headers())
    assert user_forbidden.status_code == 403
    assert user_forbidden.json()["detail"]["code"] == "NON_RETRYABLE_PERMISSION"

    admin_ok = client.get("/api/v1/admin/model-configs", headers=_admin_headers())
    assert admin_ok.status_code == 200

    denied_logs = AUDIT_LOGGER.query(actor_id="user-us10-int", target_type="admin_api", limit=20)
    assert any(item["action"] == "admin.access.denied" for item in denied_logs)
