from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from uuid import uuid4

import httpx
import pytest

from src.interfaces.langgraph.app import app


class FakeStore:
    def __init__(self) -> None:
        self.values: dict[tuple[str, ...], dict[str, dict[str, object]]] = {}
        self.get_calls = 0
        self.put_calls = 0

    async def get_item(self, namespace, key):
        self.get_calls += 1
        value = self.values.get(tuple(namespace), {}).get(key)
        return None if value is None else {"value": value}

    async def put_item(self, namespace, key, value, *, index=None):
        assert index is False
        self.put_calls += 1
        self.values.setdefault(tuple(namespace), {})[key] = dict(value)

    async def search_items(self, namespace_prefix, /, *, limit, offset):
        del limit, offset
        items = [
            {"value": value}
            for namespace, records in self.values.items()
            if namespace[: len(namespace_prefix)] == tuple(namespace_prefix)
            for value in records.values()
        ]
        return {"items": items}


class FakeClient:
    def __init__(self, store: FakeStore) -> None:
        self.store = store


@pytest.fixture
def control_environment(monkeypatch: pytest.MonkeyPatch):
    import src.interfaces.langgraph.routes.permission_profile as profile_route
    import src.agent.permission_profile.composition as profile_composition

    store = FakeStore()
    monkeypatch.setenv("AGENT_SERVER_URL", "http://127.0.0.1:2024")
    monkeypatch.setenv("AGENT_SERVER_RUNTIME_TOKEN", "runtime-token")
    monkeypatch.setenv("AGENT_SERVER_CONTROL_TOKEN", "control-token")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")
    monkeypatch.setenv("API_SERVER_URL", "http://127.0.0.1:2025")
    monkeypatch.setenv("API_SERVER_AGENT_TOKEN", "api-agent-token")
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


async def test_workspace_rules_are_bound_to_the_current_folder_and_can_be_revoked(
    control_environment, monkeypatch
):
    from src.agent.workspace.api_client import WorkspaceRuntimeBindingError
    from src.interfaces.langgraph.routes import permission_rules

    workspace_id = uuid4()
    active_version = 3

    async def require_current(workspace, version):
        assert workspace == workspace_id
        if version != active_version:
            raise WorkspaceRuntimeBindingError("WORKSPACE_BINDING_CHANGED")

    monkeypatch.setattr(permission_rules, "get_runtime_binding", require_current)
    base = f"/application/permission-rules/workspaces/{workspace_id}"
    assert (await _request("GET", f"{base}?bindingVersion=3", token="ui-token")).status_code == 403
    saved = await _request(
        "POST", f"{base}?bindingVersion=3",
        payload={"expectedRevision": 0, "rule": {
            "kind": "network", "protocol": "https", "host": "example.org", "port": 443,
            "decision": "allow",
        }},
    )
    assert saved.status_code == 200
    assert saved.json()["revision"] == 1
    rule_id = saved.json()["rules"][0]["id"]
    stale = await _request("DELETE", f"{base}/{rule_id}?bindingVersion=3&expectedRevision=0")
    assert stale.status_code == 409
    removed = await _request("DELETE", f"{base}/{rule_id}?bindingVersion=3&expectedRevision=1")
    assert removed.json()["rules"] == []
    active_version = 4
    assert (await _request("GET", f"{base}?bindingVersion=3")).status_code == 409
    assert (await _request("GET", f"{base}?bindingVersion=4")).json()["rules"] == []


@pytest.mark.asyncio
async def test_thread_selection_is_independent_of_application_default(control_environment):
    root = "/application/permission-profile"
    first = f"{root}/threads/{uuid4()}"
    second = f"{root}/threads/{uuid4()}"
    assert (await _request("GET", first, token="ui-token")).status_code == 403
    initial = await _request("GET", first)
    assert initial.status_code == 200
    assert initial.json()["record"]["revision"] == 0

    writes = await asyncio.gather(*(
        _request("PUT", first, payload={"profile": "auto_review", "expectedRevision": 0})
        for _ in range(2)
    ))
    assert sorted(response.status_code for response in writes) == [200, 409]
    saved = (await _request("GET", first)).json()["record"]
    assert saved["revision"] == 1
    assert saved["profile"] == "auto_review"
    assert (await _request("GET", second)).json()["record"]["profile"] == "ask_user"
    assert (await _request("GET", root)).json()["record"]["profile"] == "ask_user"
    malformed = await _request("PUT", second, payload={"profile": [], "expectedRevision": 0})
    assert malformed.status_code == 422


@pytest.mark.asyncio
async def test_profile_routes_initialize_compare_revision_and_reset(
    control_environment: FakeStore,
) -> None:
    """Changing a route/body/revision must not silently replace the global profile."""

    first = await _request("GET", "/application/permission-profile")
    assert first.status_code == 200
    first_body = first.json()
    assert first_body["record"]["profile"] == "ask_user"
    assert first_body["record"]["revision"] == 1
    assert first_body["record"]["schemaVersion"] == 1
    assert isinstance(first_body["record"]["updatedAt"], str) and first_body["record"][
        "updatedAt"
    ].endswith("Z")
    assert set(first_body) == {"record"}

    updated = await _request(
        "PUT",
        "/application/permission-profile",
        payload={"profile": "auto_review", "expectedRevision": 1},
    )
    assert updated.status_code == 200
    assert updated.json()["record"]["revision"] == 2
    assert updated.json()["record"]["profile"] == "auto_review"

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
    assert reset.json()["record"]["profile"] == "ask_user"
    assert reset.json()["record"]["revision"] == 3
    assert control_environment.put_calls == 3


@pytest.mark.asyncio
async def test_profile_route_updates_full_access_without_resource_dependencies(
    control_environment: FakeStore,
) -> None:
    first = await _request("GET", "/application/permission-profile")
    updated = await _request(
        "PUT",
        "/application/permission-profile",
        payload={"profile": "full_access", "expectedRevision": 1},
    )
    reset = await _request(
        "POST",
        "/application/permission-profile/reset",
        payload={"expectedRevision": 2},
    )

    assert first.status_code == 200
    assert updated.status_code == 200
    assert updated.json()["record"]["profile"] == "full_access"
    assert updated.json()["record"]["revision"] == 2
    assert reset.status_code == 200
    assert reset.json()["record"]["profile"] == "ask_user"
    assert reset.json()["record"]["revision"] == 3


@pytest.mark.asyncio
async def test_profile_route_rejects_untrusted_principals_host_and_body_before_store(
    control_environment: FakeStore,
) -> None:
    """Relaxing auth/body validation must never reach the runtime Store client."""

    assert (
        await _request("GET", "/application/permission-profile", token="ui-token")
    ).status_code == 403
    assert (
        await _request("GET", "/application/permission-profile", host="example.test")
    ).status_code == 400
    malformed = await _request(
        "PUT",
        "/application/permission-profile",
        payload={"profile": "full_access", "expectedRevision": True, "extra": True},
    )
    assert malformed.status_code == 422
    assert control_environment.get_calls == 0
    assert control_environment.put_calls == 0
