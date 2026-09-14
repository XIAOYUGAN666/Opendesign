import json
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest
from langchain_core.messages import ToolMessage

from app.agent.plugin_runtime.catalog import PluginToolCatalog
from app.agent.plugin_runtime.diagnostics import diagnose
from app.agent.plugin_runtime.registry import PluginRegistry, PluginRuntimeError
from tests.agent.test_plugin_registry import snapshot


@pytest.mark.asyncio
@pytest.mark.parametrize("running", [True, False])
async def test_health_reads_official_text_result_without_exposing_raw_output(running):
    initial = snapshot()
    descriptor = initial.connectors[0]
    registry = PluginRegistry()
    await registry.replace(initial)
    calls = []

    class Tool:
        async def ainvoke(self, request):
            calls.append(request)
            return ToolMessage(tool_call_id="diagnostic", content=json.dumps({
                "products": {"rfem": {"running": running}}, "privatePath": "C:/private/user",
            }))

    name = descriptor.connectorInstanceId + "_health_check"
    entry = SimpleNamespace(tool=Tool(), adapter_tool_name=name, risk="unknown")
    discovered = SimpleNamespace(catalog=PluginToolCatalog({name: entry}), digest=descriptor.toolCatalogDigest)
    await registry.attached(initial.hostGeneration, 1, descriptor, discovered)

    @asynccontextmanager
    async def discover(*args, **kwargs):
        yield discovered

    if running:
        result = await diagnose(registry, descriptor.connectorInstanceId, 1, 1, kind="health", discover=discover)
        assert result == {"schemaVersion": 1, "kind": "health", "status": "ready"}
    else:
        with pytest.raises(PluginRuntimeError, match="softwareUnavailable"):
            await diagnose(registry, descriptor.connectorInstanceId, 1, 1, kind="health", discover=discover)
    assert len(calls) == 1 and calls[0]["args"] == {}


@pytest.mark.asyncio
async def test_health_reads_fastmcp_string_structured_result():
    initial = snapshot()
    descriptor = initial.connectors[0]
    registry = PluginRegistry()
    await registry.replace(initial)

    class Tool:
        async def ainvoke(self, request):
            return ToolMessage(
                tool_call_id="diagnostic",
                content=json.dumps({"products": {"rfem": {"running": True}}}),
                artifact={
                    "structured_content": {
                        "result": json.dumps(
                            {"products": {"rfem": {"running": True}}}
                        )
                    }
                },
            )

    name = descriptor.connectorInstanceId + "_health_check"
    entry = SimpleNamespace(tool=Tool(), adapter_tool_name=name, risk="unknown")
    discovered = SimpleNamespace(
        catalog=PluginToolCatalog({name: entry}),
        digest=descriptor.toolCatalogDigest,
    )
    await registry.attached(initial.hostGeneration, 1, descriptor, discovered)

    @asynccontextmanager
    async def discover(*args, **kwargs):
        yield discovered

    assert await diagnose(
        registry,
        descriptor.connectorInstanceId,
        1,
        1,
        kind="health",
        discover=discover,
    ) == {"schemaVersion": 1, "kind": "health", "status": "ready"}
