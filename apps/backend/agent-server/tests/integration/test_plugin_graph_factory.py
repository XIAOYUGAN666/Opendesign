from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest
from app.agent.plugin_runtime.composition import PluginRuntimeComposition
from app.agent.plugin_runtime.discovery import discover_connector
from app.agent.plugin_runtime.preferences import (
    PluginPreferences,
    PublicPluginPreferenceStoreAdapter,
)
from app.agent.plugin_runtime.run_scope import plugin_run_scope
from fastmcp import Client, FastMCP
from tests.agent.test_plugin_preferences import Store
from tests.agent.test_plugin_registry import snapshot


@pytest.mark.asyncio
async def test_per_connector_failure_isolation_and_full_run_scope_teardown():
    composition = PluginRuntimeComposition()
    server = FastMCP("scope")

    @server.tool
    def native(value: int) -> dict:
        return {"value": value}

    initial = snapshot()
    first = initial.connectors[0]
    async with discover_connector(
        first, expected_digest=None, client_factory=lambda _: Client(server)
    ) as result:
        first = first.model_copy(update={"toolCatalogDigest": result.digest})
    second = first.model_copy(
        update={
            "connectorInstanceId": "ci_" + "2" * 32,
            "url": "http://127.0.0.1:8766/mcp",
        }
    )
    initial = initial.model_copy(update={"connectors": [first, second]})
    await composition.registry.replace(initial)
    for descriptor in initial.connectors:
        await composition.registry.attached(
            initial.hostGeneration, 1, descriptor, object()
        )
    opened, closed = [], []

    @asynccontextmanager
    async def discover(descriptor, **kwargs):
        if descriptor.connectorInstanceId == second.connectorInstanceId:
            raise ConnectionError("test-only endpoint failure")
        async with discover_connector(
            descriptor, client_factory=lambda _: Client(server), **kwargs
        ) as result:
            opened.append(descriptor.connectorInstanceId)
            try:
                yield result
            finally:
                closed.append(descriptor.connectorInstanceId)

    preferences = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())),
        composition.writer_lock,
    )
    async with plugin_run_scope(
        composition=composition, preferences=preferences, discover=discover
    ) as catalog:
        assert len(catalog.tools) == 1
        assert not closed
        message = await catalog.tools[0].ainvoke(
            {
                "type": "tool_call",
                "id": "test",
                "name": catalog.tools[0].name,
                "args": {"value": 42},
            }
        )
        assert message.artifact["structured_content"] == {"value": 42}
    assert opened == closed == [first.connectorInstanceId]


@pytest.mark.asyncio
async def test_introspection_does_not_open_plugin_connections(monkeypatch):
    import app.agent.agent as module
    from app.agent.inspection import InspectionGraphCache

    monkeypatch.setitem(
        module.get_inspection_graph.__globals__, "_cache", InspectionGraphCache()
    )

    def forbidden(*args, **kwargs):
        raise AssertionError("introspection touched plugin runtime")

    from app.agent.plugin_runtime import run_scope
    monkeypatch.setattr(run_scope, "capture_logical_scope", forbidden)
    monkeypatch.setattr(module, "borrow_logical_catalog", forbidden)
    graph = object()
    monkeypatch.setattr(module, "build_agent_graph", lambda **_kwargs: graph)
    async with module.agent({}, SimpleNamespace(execution_runtime=None)) as result:
        assert result is graph
