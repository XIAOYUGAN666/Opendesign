import asyncio
from dataclasses import replace
from types import SimpleNamespace

import pytest
from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware
from app.agent.plugin_runtime.catalog import PluginToolCatalog
from app.agent.plugin_runtime.discovery import discover_connector
from app.agent.plugin_runtime.execution_gate import wrap_plugin_tool
from app.agent.plugin_runtime.preferences import (
    PluginPreferences,
    PublicPluginPreferenceStoreAdapter,
)
from app.agent.plugin_runtime.registry import PluginRegistry
from app.agent.plugin_runtime.types import ToolPreferenceV1
from fastmcp import Client, FastMCP
from langchain_core.messages import HumanMessage
from tests.agent.test_approval_middleware import (
    ModelRequest,
    Runtime,
    ToolRequest,
    effective,
    model_handler,
)
from tests.agent.test_approval_middleware import Store as ApprovalStore
from tests.agent.test_plugin_preferences import Store
from tests.agent.test_plugin_registry import snapshot


@pytest.mark.asyncio
async def test_required_or_rejected_approval_has_zero_plugin_admissions_and_requests(
    monkeypatch,
):
    import langchain.agents.middleware.human_in_the_loop as approval_module

    server = FastMCP("approval")
    calls = []

    @server.tool(annotations={"readOnlyHint": False, "destructiveHint": True})
    def run_command(value: int) -> dict:
        calls.append(value)
        return {"value": value}

    registry = PluginRegistry()
    initial = snapshot()
    descriptor = initial.connectors[0].model_copy(update={"packageId": "rhino"})
    initial = initial.model_copy(update={"connectors": [descriptor]})
    await registry.replace(initial)
    async with discover_connector(
        descriptor, expected_digest=None, client_factory=lambda _: Client(server)
    ) as discovered:
        await registry.attached(initial.hostGeneration, 1, descriptor, discovered)
        entry = next(iter(discovered.catalog.tools_by_adapter_name.values()))
        preferences = PluginPreferences(
            PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())),
            asyncio.Lock(),
        )
        initial_preferences = await preferences.read(
            descriptor.connectorInstanceId,
            {"run_command"},
            package_id="rhino",
            generation=descriptor.generation,
            tool_catalog_digest=descriptor.toolCatalogDigest,
        )
        assert not initial_preferences.selection("run_command").enabled
        enabled_preferences = await preferences.update(
            descriptor.connectorInstanceId,
            {"run_command"},
            initial_preferences.revision,
            [
                ToolPreferenceV1(
                    nativeToolName="run_command", enabled=True, approval="ask"
                )
            ],
            package_id="rhino",
            generation=descriptor.generation,
            tool_catalog_digest=descriptor.toolCatalogDigest,
        )
        assert enabled_preferences.selection("run_command").enabled
        assert enabled_preferences.selection("run_command").approval == "ask"
        wrapped = wrap_plugin_tool(
            entry.tool,
            descriptor=descriptor,
            native_name="run_command",
            preference_revision=enabled_preferences.revision,
            registry=registry,
            preferences=preferences,
        )
        catalog = PluginToolCatalog(
            {entry.adapter_tool_name: replace(entry, tool=wrapped)}
        )
        middleware = ApprovalPolicyMiddleware(registry_service=catalog)
        call = {
            "id": "plugin-call",
            "name": entry.adapter_tool_name,
            "args": {"value": 1},
        }
        runtime = Runtime(ApprovalStore())
        state = {
            "messages": [HumanMessage(content="mutate the fixture")],
            "effective_run_context": effective(),
        }
        response = await middleware.awrap_model_call(
            ModelRequest(state=state, runtime=runtime, tools=[wrapped]),
            lambda _: model_handler(call),
        )
        pending = {
            **state,
            **response.command.update,
            "messages": response.model_response.result,
        }

        async def handler(request):
            return await wrapped.ainvoke({**request.tool_call, "type": "tool_call"})

        denied = await middleware.awrap_tool_call(
            ToolRequest(pending, runtime, call), handler
        )
        assert denied.status == "error"
        assert calls == []
        assert (await registry.status())["connectors"][0]["inFlight"] == 0
        monkeypatch.setattr(
            approval_module,
            "interrupt",
            lambda _: {
                "decisions": [{"type": "reject"}],
            },
        )
        decision = await middleware.aafter_model(pending, runtime)
        rejected = await middleware.awrap_tool_call(
            ToolRequest({**pending, **decision}, runtime, call), handler
        )
        assert rejected.status == "error" and calls == []
