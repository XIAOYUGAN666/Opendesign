from __future__ import annotations

import asyncio
import importlib
from types import SimpleNamespace
from uuid import UUID

import httpx
import pytest
from starlette.applications import Starlette

from app.workspaces import http_client
from app.workspaces.api_client import get_runtime_binding, get_thread_metadata

THREAD = UUID("11111111-1111-4111-8111-111111111111")
WORKSPACE = UUID("22222222-2222-4222-8222-222222222222")


@pytest.fixture
def clients(monkeypatch):
    created = []
    requests = []
    original = httpx.AsyncClient

    def reply(request):
        requests.append(request)
        payload = (
            {"workspaceId": str(WORKSPACE), "workspaceBindingVersion": 1,
             "workspaceStatus": "active", "bindingAvailability": "available", "syncPolicyVersion": 1}
            if request.url.path.endswith("runtime-binding")
            else {"metadata": {"title": f"fresh-{len(requests)}"}}
        )
        return httpx.Response(200, json=payload)

    def create(**kwargs):
        assert kwargs == {"trust_env": False, "timeout": 5.0}
        client = original(**kwargs, transport=httpx.MockTransport(reply))
        created.append(client)
        return client

    monkeypatch.setattr(http_client, "httpx", SimpleNamespace(**{**vars(httpx), "AsyncClient": create}))
    monkeypatch.setenv("AGENT_SERVER_URL", "http://127.0.0.1:8123")
    monkeypatch.setenv("API_SERVER_URL", "http://127.0.0.1:8124")
    return created, requests


@pytest.mark.asyncio
async def test_auth_reads_reuse_one_client_but_read_identity_and_authority_each_time(monkeypatch, clients):
    created, requests = clients
    async with http_client.workspace_http_client_lifespan():
        for index in range(2):
            monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", f"ui-{index}")
            monkeypatch.setenv("API_SERVER_AGENT_TOKEN", f"api-{index}")
            monkeypatch.setenv("API_SERVER_URL", f"http://127.0.0.1:{8124 + index}")
            assert await get_thread_metadata(THREAD) == {"title": f"fresh-{index * 2 + 1}"}
            assert (await get_runtime_binding(WORKSPACE, 1)).workspace_id == WORKSPACE
        assert len(created) == 1
        assert not created[0].is_closed
    assert created[0].is_closed
    assert len(requests) == 4
    assert [request.headers["authorization"] for request in requests] == ["Bearer ui-0", "Bearer api-0", "Bearer ui-1", "Bearer api-1"]
    assert [request.url.port for request in requests] == [8123, 8124, 8123, 8125]
    assert all(request.url.params["bindingVersion"] == "1" for request in requests[1::2])


@pytest.mark.asyncio
async def test_direct_calls_without_lifespan_keep_short_owned_clients(clients):
    created, _ = clients
    async with http_client.workspace_http_client() as first:
        assert not first.is_closed
    async with http_client.workspace_http_client() as second:
        assert second is not first
    assert len(created) == 2
    assert all(client.is_closed for client in created)


@pytest.mark.asyncio
async def test_other_event_loop_never_borrows_active_client(clients):
    created, _ = clients
    async with http_client.workspace_http_client_lifespan():
        async with http_client.workspace_http_client() as owner:
            async def isolated():
                async with http_client.workspace_http_client() as other:
                    assert other is not owner
            await asyncio.to_thread(lambda: asyncio.run(isolated()))
            assert not owner.is_closed
            assert len(created) == 2
            assert created[1].is_closed
    assert all(client.is_closed for client in created)


@pytest.mark.asyncio
@pytest.mark.parametrize("fail", [False, True])
async def test_control_lifespan_closes_client_after_reconciler_and_releases_owner(monkeypatch, tmp_path, clients, fail):
    module = importlib.import_module("app.control_api.app")
    from app.workspace_runtime.sandbox.owner_lock import AgentSandboxOwnerLock
    created, _ = clients
    events = []
    monkeypatch.setenv("AGENT_SERVER_STATE_DIR", str(tmp_path))
    monkeypatch.setenv("E2B_API_KEY", "fixture")
    monkeypatch.setattr(module, "get_skill_runtime_registry", lambda: None)

    async def prewarm():
        assert len(created) == 1 and not created[0].is_closed
        await asyncio.sleep(0)
        if fail:
            raise RuntimeError("fixture prewarm failure")

    async def reconcile(_):
        try:
            await asyncio.Event().wait()
        finally:
            assert not created[0].is_closed
            events.append("reconciler stopped")

    monkeypatch.setattr(module, "get_inspection_graph", prewarm)
    monkeypatch.setattr(module, "_sandbox_reconciler_loop", reconcile)
    app = Starlette()
    if fail:
        with pytest.raises(RuntimeError, match="fixture prewarm failure"):
            async with module._lifespan(app):
                pytest.fail("failed startup must not become ready")
    else:
        async with module._lifespan(app):
            assert not created[0].is_closed
    assert events == ["reconciler stopped"]
    assert created[0].is_closed
    assert app.state.sandbox_owner is None
    assert app.state.sandbox_reconciler_task is None
    owner = AgentSandboxOwnerLock.acquire(tmp_path)
    owner.release()
