from contextlib import asynccontextmanager

import httpx
import pytest
from starlette.applications import Starlette

from app.control_api import plugin_runtime as api
from app.agent.plugin_runtime.composition import PluginRuntimeComposition
from app.agent.plugin_runtime.registry import PluginRuntimeError
from tests.agent.test_plugin_registry import snapshot


@pytest.fixture
def application(monkeypatch):
    monkeypatch.setenv("AGENT_SERVER_URL", "http://127.0.0.1:8199")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-test")
    monkeypatch.setenv("AGENT_SERVER_RUNTIME_TOKEN", "runtime-test")
    monkeypatch.setattr(api, "get_plugin_runtime_composition", lambda: composition)
    composition = PluginRuntimeComposition()

    @asynccontextmanager
    async def failing_discovery(*args, **kwargs):
        raise PluginRuntimeError("capabilityDrift")
        yield

    monkeypatch.setattr(api, "discover_connector", failing_discovery)
    return Starlette(routes=api.routes)


@pytest.mark.asyncio
async def test_host_snapshot_safe_failure_is_visible_to_ui_without_secret(application):
    descriptor = snapshot()
    payload = descriptor.model_dump()
    token = descriptor.connectors[0].bearerToken.get_secret_value()
    payload["connectors"][0]["bearerToken"] = token
    async with httpx.AsyncClient(transport=httpx.ASGITransport(application), base_url="http://127.0.0.1:8199") as client:
        response = await client.put("/plugin-runtime/host-snapshot", json=payload, headers={"authorization": "Bearer runtime-test"})
        assert response.status_code == 200
        assert response.json()["connectors"][0]["status"] == "capabilityDrift"
        assert token not in response.text and "bearerToken" not in response.text
        visible = await client.get("/plugin-runtime/connectors", headers={"authorization": "Bearer ui-test"})
        assert visible.status_code == 200
        assert token not in visible.text


@pytest.mark.parametrize("method,path,token", [
    ("PUT", "/plugin-runtime/host-snapshot", "ui-test"),
    ("POST", "/plugin-runtime/renew", "ui-test"),
    ("GET", "/plugin-runtime/status", "ui-test"),
    ("GET", "/plugin-runtime/connectors", "runtime-test"),
    ("GET", "/plugin-runtime/connectors", "unknown"),
])
@pytest.mark.asyncio
async def test_host_and_ui_roles_are_separate(application, method, path, token):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(application), base_url="http://127.0.0.1:8199") as client:
        response = await client.request(method, path, headers={"authorization": "Bearer " + token}, json={})
        assert response.status_code == 403


@pytest.mark.asyncio
async def test_strict_host_query_duplicate_json_and_bounded_body(application):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(application), base_url="http://127.0.0.1:8199", headers={"authorization": "Bearer runtime-test"}) as client:
        assert (await client.get("/plugin-runtime/status", headers={"host": "localhost:8199"})).status_code == 400
        assert (await client.get("/plugin-runtime/status?token=x")).status_code == 400
        assert (await client.post("/plugin-runtime/renew", content='{"revision":1,"revision":2}')).status_code == 422
        assert (await client.put("/plugin-runtime/host-snapshot", content="x" * 65537)).status_code == 413


@pytest.mark.asyncio
@pytest.mark.parametrize("field,value", [("url", "http://elsewhere/mcp"), ("headers", {}),
    ("tool", "run_rfem_script"), ("args", {}), ("script", "print(1)"), ("pid", 123), ("path", "C:/private")])
async def test_fixed_diagnostics_reject_arbitrary_invocation_fields(application, field, value):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(application), base_url="http://127.0.0.1:8199",
                                 headers={"authorization": "Bearer ui-test"}) as client:
        response = await client.post("/plugin-runtime/connectors/ci_" + "1" * 32 + "/diagnostics/rfem",
                                     json={"expectedGeneration": 1, "expectedRevision": 1, "kind": "health", field: value})
        assert response.status_code == 422
