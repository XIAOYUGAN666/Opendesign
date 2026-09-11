from __future__ import annotations

from contextlib import asynccontextmanager

import httpx
import pytest

from app.control_api.app import app


class FakeStore:
    def __init__(self) -> None:
        self.value: dict[str, object] | None = None
        self.get_calls = 0
        self.put_calls = 0

    async def get_item(self, namespace, key):
        assert tuple(namespace) == ("application", "permission-profile")
        assert key == "current"
        self.get_calls += 1
        return None if self.value is None else {"value": self.value}

    async def put_item(self, namespace, key, value, *, index=None):
        assert tuple(namespace) == ("application", "permission-profile")
        assert key == "current"
        assert index is False
        self.put_calls += 1
        self.value = dict(value)


class FakeClient:
    def __init__(self, store: FakeStore) -> None:
        self.store = store


@pytest.fixture
def control_environment(monkeypatch: pytest.MonkeyPatch):
    import app.control_api.permission_profile as profile_route
    import app.permission_profile.composition as profile_composition

    store = FakeStore()
    monkeypatch.setenv("AGENT_SERVER_URL", "http://127.0.0.1:2024")
    monkeypatch.setenv("AGENT_SERVER_RUNTIME_TOKEN", "runtime-token")
    monkeypatch.setenv("AGENT_SERVER_CONTROL_TOKEN", "control-token")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")
    monkeypatch.setattr(profile_composition, "_process_composition", None)

    @asynccontextmanager
    async def fake_client(*, url: str, headers: dict[str, str]):
        assert url == "http://127.0.0.1:2024"
        assert headers == {"authorization": "Bearer runtime-token"}
        yield FakeClient(store)

    monkeypatch.setattr(profile_route, "get_client", fake_client)
    return store


async def _request(
    method: str,
    path: str,
    *,
    token: str = "control-token",
    payload: object | None = None,
    host: str = "127.0.0.1:2024",
) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://127.0.0.1:2024"
    ) as client:
        return await client.request(
            method,
            path,
            headers={"authorization": f"Bearer {token}", "host": host},
            json=payload,
        )


@pytest.mark.asyncio
async def test_profile_routes_initialize_compare_revision_and_reset(
    control_environment: FakeStore,
) -> None:
    """Changing a route/body/revision must not silently replace the global profile."""

    first = await _request("GET", "/application/permission-profile")
    assert first.status_code == 200
    first_body = first.json()
    assert first_body["profile"] == "ask_user"
    assert first_body["revision"] == 1
    assert first_body["schemaVersion"] == 1
    assert isinstance(first_body["updatedAt"], str) and first_body["updatedAt"].endswith("Z")

    updated = await _request(
        "PUT",
        "/application/permission-profile",
        payload={"profile": "auto_review", "expectedRevision": 1},
    )
    assert updated.status_code == 200
    assert updated.json()["revision"] == 2
    assert updated.json()["profile"] == "auto_review"

    stale = await _request(
        "PUT",
        "/application/permission-profile",
        payload={"profile": "ask_user", "expectedRevision": 1},
    )
    assert stale.status_code == 409
    assert stale.json() == {
        "error": {"category": "PERMISSION_PROFILE_CONFLICT", "retryable": True}
    }

    reset = await _request(
        "POST",
        "/application/permission-profile/reset",
        payload={"expectedRevision": 2},
    )
    assert reset.status_code == 200
    assert reset.json()["profile"] == "ask_user"
    assert reset.json()["revision"] == 3
    assert control_environment.put_calls == 3


@pytest.mark.asyncio
async def test_profile_route_rejects_untrusted_principals_host_and_body_before_store(
    control_environment: FakeStore,
) -> None:
    """Relaxing auth/body validation must never reach the runtime Store client."""

    assert (
        await _request("GET", "/application/permission-profile", token="ui-token")
    ).status_code == 403
    assert (
        await _request(
            "GET", "/application/permission-profile", host="example.test"
        )
    ).status_code == 400
    malformed = await _request(
        "PUT",
        "/application/permission-profile",
        payload={"profile": "full_access", "expectedRevision": True, "extra": True},
    )
    assert malformed.status_code == 422
    assert control_environment.get_calls == 0
    assert control_environment.put_calls == 0
