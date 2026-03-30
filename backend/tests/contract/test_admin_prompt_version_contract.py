from fastapi.testclient import TestClient

from main import app


def _admin_headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer dev-local-key",
        "X-Tenant-Id": "demo-tenant",
        "X-Client-Id": "admin-console-us8-contract",
        "X-User-Id": "admin-us8-contract",
        "X-Role": "admin",
    }


def test_admin_prompt_version_contract() -> None:
    client = TestClient(app)

    create_v1 = client.post(
        "/api/v1/admin/prompt-versions",
        headers=_admin_headers(),
        json={"prompt_key": "chat.default", "content": "v1: stable prompt"},
    )
    assert create_v1.status_code == 201
    p1 = create_v1.json()
    assert p1["prompt_key"] == "chat.default"
    assert p1["version"] >= 1
    assert p1["status"] in {"draft", "active"}

    publish = client.post(
        "/api/v1/admin/prompt-versions/chat.default/publish",
        headers=_admin_headers(),
        json={"version": p1["version"]},
    )
    assert publish.status_code == 200
    assert publish.json()["status"] == "active"

    create_v2 = client.post(
        "/api/v1/admin/prompt-versions",
        headers=_admin_headers(),
        json={"prompt_key": "chat.default", "content": "v2: changed prompt"},
    )
    assert create_v2.status_code == 201

    rollback = client.post(
        "/api/v1/admin/prompt-versions/chat.default/rollback",
        headers=_admin_headers(),
        json={"target_version": p1["version"], "reason": "regression"},
    )
    assert rollback.status_code == 200
    rolled = rollback.json()
    assert rolled["prompt_key"] == "chat.default"
    assert rolled["version"] == p1["version"]
    assert rolled["status"] == "active"
