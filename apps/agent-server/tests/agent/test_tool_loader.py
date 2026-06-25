from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from langchain_tavily import TavilySearch

from app.agent.capabilities.models import Capability, CapabilityRegistry
from app.agent.tool_loader import (
    load_tool_inventory,
    mcp_runtime_provider_specs,
    static_tool_metadata,
)
from app.mcp.client import McpProviderFailure
from app.settings import MissingSettingsError
from app.tool_runtime.schema import ProviderRuntime, ToolRuntime, ToolRuntimeState


class FakeSessionManager:
    def __init__(
        self,
        *,
        tools: list[object] | None = None,
        failures: list[McpProviderFailure] | None = None,
    ) -> None:
        self.tools = tools or []
        self.failures = failures or []
        self.providers: list[object] = []

    async def load_runtime_tools(
        self,
        providers: list[object],
    ) -> tuple[list[object], list[McpProviderFailure]]:
        self.providers = providers
        return self.tools, self.failures


@pytest.fixture
def capabilities() -> CapabilityRegistry:
    return CapabilityRegistry(
        capabilities=[
            Capability(
                capabilityId="rfem_software",
                providerId="dlubal-rfem-mcp_server",
                domain="engineering_software",
                resourceType="desktop_software",
                actions=["read", "execute"],
                risks=["read", "execute"],
                execution="mcp",
            ),
            Capability(
                capabilityId="web_search",
                providerId="opendesign-system",
                domain="web",
                resourceType="external_web",
                actions=["search"],
                risks=["external_effect"],
                execution="server",
            ),
        ]
    )


def runtime_state(*, web_search_enabled: bool = True) -> ToolRuntimeState:
    return ToolRuntimeState(
        revision=3,
        providers=[
            ProviderRuntime(
                providerId="dlubal-rfem-mcp_server",
                status="running",
                endpoint="http://127.0.0.1:8765/mcp",
                sessionMode="stateful",
            ),
            ProviderRuntime(providerId="stopped-provider", status="stopped"),
            ProviderRuntime(providerId="opendesign-system", status="running"),
        ],
        tools=[
            ToolRuntime(
                toolName="dlubal_rfem_get_active_model_info",
                capabilityId="rfem_software",
                providerId="dlubal-rfem-mcp_server",
                action="read",
                risks=["read"],
                enabled=True,
                execution="mcp",
            ),
            ToolRuntime(
                toolName="dlubal_rfem_run_rfem_script",
                capabilityId="rfem_software",
                providerId="dlubal-rfem-mcp_server",
                action="execute",
                risks=["execute"],
                enabled=False,
                execution="mcp",
            ),
            ToolRuntime(
                toolName="web_search",
                capabilityId="web_search",
                providerId="opendesign-system",
                action="search",
                risks=["external_effect"],
                enabled=web_search_enabled,
                execution="server",
            ),
        ],
    )


def test_mcp_runtime_provider_specs_use_running_runtime_providers() -> None:
    specs = mcp_runtime_provider_specs(runtime_state())

    assert len(specs) == 1
    spec = specs[0]
    assert spec.providerId == "dlubal-rfem-mcp_server"
    assert spec.endpoint == "http://127.0.0.1:8765/mcp"
    assert spec.sessionMode == "stateful"
    assert spec.runtimeRevision == 3


def test_static_tool_metadata_uses_tool_runtime_action_and_risks(
    capabilities: CapabilityRegistry,
) -> None:
    metadata = static_tool_metadata(capabilities, runtime_state())
    script = next(item for item in metadata if item.name == "dlubal_rfem_run_rfem_script")

    assert script.action == "execute"
    assert script.risks == ["execute"]


@pytest.mark.asyncio
async def test_tool_inventory_keeps_disabled_mcp_tools_for_dynamic_filtering(
    capabilities: CapabilityRegistry,
) -> None:
    enabled = SimpleNamespace(name="dlubal_rfem_get_active_model_info")
    disabled = SimpleNamespace(name="dlubal_rfem_run_rfem_script")
    session_manager = FakeSessionManager(tools=[enabled, disabled])

    loaded = await load_tool_inventory(
        capabilities,
        runtime_state(),
        session_manager=session_manager,
    )

    assert [tool.name for tool in loaded.tools] == [
        "web_search",
        "dlubal_rfem_get_active_model_info",
        "dlubal_rfem_run_rfem_script",
    ]
    assert {item.name for item in loaded.inventory.items} == {
        "dlubal_rfem_get_active_model_info",
        "dlubal_rfem_run_rfem_script",
        "web_search",
    }


@pytest.mark.asyncio
async def test_tool_inventory_registers_disabled_native_web_search_without_tavily_key(
    capabilities: CapabilityRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    with pytest.MonkeyPatch.context() as context:
        context.setattr("app.tools.native.web_search.TavilySearch", None)
        loaded = await load_tool_inventory(
            capabilities,
            runtime_state(web_search_enabled=False),
            session_manager=FakeSessionManager(),
        )

    assert [tool.name for tool in loaded.tools] == ["web_search"]


def test_native_web_search_uses_registry_name_and_lazy_tavily(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    with pytest.MonkeyPatch.context() as context:
        tavily_type = Mock()
        tavily = tavily_type.return_value
        tavily.invoke.return_value = {"answer": "sunny"}
        context.setattr("app.tools.native.web_search.TavilySearch", tavily_type)
        from app.tools.native.web_search import create_web_search_tool

        tool = create_web_search_tool()
        result = tool.invoke({"query": "南京天气"})

    assert tool.name == "web_search"
    tavily_type.assert_called_once_with()
    tavily.invoke.assert_called_once()
    payload = tavily.invoke.call_args.args[0]
    assert payload["query"] == "南京天气"
    assert result == {"answer": "sunny"}


def test_native_web_search_requires_tavily_key_only_when_called(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    from app.tools.native.web_search import create_web_search_tool

    tool = create_web_search_tool()

    with pytest.raises(MissingSettingsError) as exc_info:
        tool.invoke({"query": "南京天气"})

    assert exc_info.value.missing == ("TAVILY_API_KEY",)


@pytest.mark.asyncio
async def test_tool_loader_reports_failed_mcp_provider_without_registry_writeback(
    capabilities: CapabilityRegistry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    failure = McpProviderFailure("dlubal-rfem-mcp_server", "connection refused")
    loaded = await load_tool_inventory(
        capabilities,
        runtime_state(),
        session_manager=FakeSessionManager(failures=[failure]),
    )

    assert [tool.name for tool in loaded.tools] == ["web_search"]
    assert "mcp_provider_failed" in caplog.text
    assert caplog.records[0].provider_id == "dlubal-rfem-mcp_server"
    assert caplog.records[0].error == "connection refused"


def test_real_tavily_schema_exposes_official_dynamic_search_options(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    schema = TavilySearch().args_schema.model_json_schema()["properties"]
    assert {
        "query",
        "topic",
        "search_depth",
        "include_domains",
        "exclude_domains",
    } <= schema.keys()
    assert "max_results" not in schema
    assert "include_answer" not in schema
