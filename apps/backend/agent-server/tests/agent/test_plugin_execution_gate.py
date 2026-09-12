import asyncio
from types import SimpleNamespace

import pytest
from langchain_core.tools import StructuredTool

from app.agent.plugin_runtime.execution_gate import wrap_plugin_tool
from app.agent.plugin_runtime.preferences import PluginPreferences, PublicPluginPreferenceStoreAdapter
from app.agent.plugin_runtime.registry import PluginRegistry, PluginRuntimeError
from app.agent.plugin_runtime.types import ToolPreferenceV1
from tests.agent.test_plugin_preferences import Store
from tests.agent.test_plugin_registry import snapshot


@pytest.mark.asyncio
async def test_disable_or_generation_change_blocks_already_built_tool_before_dispatch():
    calls = []

    async def call(**args):
        calls.append(args)
        return "ok", {"structured_content": args}

    tool = StructuredTool(name="fixture", description="fixture", args_schema={"type": "object"},
                          coroutine=call, response_format="content_and_artifact", metadata={"mcp": {"tool": {}}})
    registry = PluginRegistry()
    initial = snapshot()
    await registry.replace(initial)
    descriptor = initial.connectors[0]
    await registry.attached(initial.hostGeneration, 1, descriptor, object())
    prefs = PluginPreferences(PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())), asyncio.Lock())
    wrapped = wrap_plugin_tool(tool, descriptor=descriptor, native_name="fixture", preference_revision=1,
                               registry=registry, preferences=prefs)
    result = await wrapped.ainvoke({"name": "fixture", "args": {}, "id": "call-1", "type": "tool_call"})
    assert result.artifact == {"structured_content": {}}
    assert wrapped.args_schema == tool.args_schema and wrapped.metadata == tool.metadata
    await prefs.update(descriptor.connectorInstanceId, {"fixture"}, 1,
                       [ToolPreferenceV1(nativeToolName="fixture", enabled=False, approval="ask")])
    with pytest.raises(PluginRuntimeError, match="toolSelectionChanged"):
        await wrapped.ainvoke({})
    assert len(calls) == 1
    assert (await registry.status())["connectors"][0]["inFlight"] == 0


@pytest.mark.asyncio
async def test_drain_race_rejects_new_calls_but_finishes_existing_call():
    entered, release = asyncio.Event(), asyncio.Event()

    async def call(**args):
        entered.set()
        await release.wait()
        return "done"

    registry = PluginRegistry()
    initial = snapshot()
    await registry.replace(initial)
    descriptor = initial.connectors[0]
    await registry.attached(initial.hostGeneration, 1, descriptor, object())
    prefs = PluginPreferences(PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())), asyncio.Lock())
    wrapped = wrap_plugin_tool(StructuredTool(name="fixture", description="fixture", args_schema={}, coroutine=call),
        descriptor=descriptor, native_name="fixture", preference_revision=1, registry=registry, preferences=prefs)
    pending = asyncio.create_task(wrapped.ainvoke({}))
    await entered.wait()
    assert await registry.drain(descriptor.connectorInstanceId, 1) == 1
    with pytest.raises(PluginRuntimeError, match="connectorDraining"):
        await wrapped.ainvoke({})
    release.set()
    assert await pending == "done"
