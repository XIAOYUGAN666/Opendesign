from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from langchain_tavily import TavilySearch

from app.agent.tool_loader import build_mcp_server_config, load_tool_inventory
from app.mcp.client import McpProviderFailure
from app.settings import MissingSettingsError
from app.tool_registry.schema import ToolRegistrySnapshot


@pytest.fixture
def registry() -> ToolRegistrySnapshot:
    return ToolRegistrySnapshot.model_validate(
        {
            "revision": 3,
            "updatedAt": "2026-06-21T00:00:00Z",
            "providers": [
                {
                    "id": "dlubal-rfem-mcp_server",
                    "name": "Dlubal RFEM",
                    "kind": "mcp",
                    "status": "running",
                    "endpoint": "http://127.0.0.1:8765/mcp",
                    "version": "0.2.0",
                },
                {
                    "id": "stopped-provider",
                    "kind": "mcp",
                    "status": "stopped",
                },
            ],
            "tools": [
                {
                    "name": "dlubal_rfem_get_active_model_info",
                    "displayName": "读取当前模型",
                    "provider": "dlubal-rfem-mcp_server",
                    "kind": "mcp",
                    "category": "read",
                    "risk": "read",
                    "enabled": True,
                    "description": "Read active RFEM model metadata.",
                    "source": "manifest",
                    "interrupt": {"required": False},
                },
                {
                    "name": "dlubal_rfem_run_rfem_script",
                    "displayName": "执行 RFEM 脚本",
                    "provider": "dlubal-rfem-mcp_server",
                    "kind": "mcp",
                    "category": "execute",
                    "risk": "execute",
                    "enabled": False,
                    "description": "Execute RFEM script.",
                    "source": "manifest",
                    "interrupt": {
                        "required": True,
                        "allowedDecisions": ["approve", "reject"],
                    },
                },
            ],
        }
    )


@pytest.fixture
def registry_with_web_search(registry: ToolRegistrySnapshot) -> ToolRegistrySnapshot:
    return with_web_search(registry, enabled=True)


@pytest.fixture
def registry_with_disabled_web_search(
    registry: ToolRegistrySnapshot,
) -> ToolRegistrySnapshot:
    return with_web_search(registry, enabled=False)


def with_web_search(
    registry: ToolRegistrySnapshot,
    *,
    enabled: bool,
) -> ToolRegistrySnapshot:
    raw = registry.model_dump(mode="json", by_alias=True)
    raw["providers"].append(
        {
            "id": "opendesign-agent-native",
            "name": "OpenDesign 内置工具",
            "kind": "native",
            "status": "running",
            "reloadPolicy": "dynamic_filter",
        }
    )
    raw["tools"].append(
        {
            "name": "web_search",
            "displayName": "网页搜索",
            "provider": "opendesign-agent-native",
            "kind": "native",
            "category": "search",
            "risk": "external_effect",
            "enabled": enabled,
            "description": "使用 Tavily 进行外部网页搜索",
            "source": "builtin",
            "domain": "web",
            "capability": "search",
            "origin": "builtin",
            "execution": "server",
            "requirements": {"env": ["TAVILY_API_KEY"]},
            "ui": {"placement": "composer"},
            "interrupt": {"required": False},
        }
    )
    return ToolRegistrySnapshot.model_validate(raw)


def test_build_mcp_server_config_uses_running_mcp_providers(
    registry: ToolRegistrySnapshot,
) -> None:
    config = build_mcp_server_config(registry)

    assert config == {
        "dlubal-rfem-mcp_server": {
            "transport": "http",
            "url": "http://127.0.0.1:8765/mcp",
        }
    }


@pytest.mark.asyncio
async def test_tool_inventory_keeps_disabled_mcp_tools_for_dynamic_filtering(
    registry: ToolRegistrySnapshot,
) -> None:
    enabled = SimpleNamespace(name="dlubal_rfem_get_active_model_info")
    disabled = SimpleNamespace(name="dlubal_rfem_run_rfem_script")
    with patch(
        "app.agent.tool_loader.load_mcp_tools",
        new=AsyncMock(return_value=([enabled, disabled], [])),
    ):
        tools = await load_tool_inventory(registry)

    assert tools == [enabled, disabled]


@pytest.mark.asyncio
async def test_tool_inventory_registers_disabled_native_web_search_without_tavily_key(
    registry_with_disabled_web_search: ToolRegistrySnapshot,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    with patch("app.tools.native.web_search.TavilySearch", autospec=True) as tavily_type:
        with patch(
            "app.agent.tool_loader.load_mcp_tools",
            new=AsyncMock(return_value=([], [])),
        ):
            tools = await load_tool_inventory(registry_with_disabled_web_search)

    tavily_type.assert_not_called()
    assert [tool.name for tool in tools] == ["web_search"]


def test_native_web_search_uses_registry_name_and_lazy_tavily(
    registry_with_web_search: ToolRegistrySnapshot,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    with patch("app.tools.native.web_search.TavilySearch", autospec=True) as tavily_type:
        tavily = tavily_type.return_value
        tavily.invoke.return_value = {"answer": "sunny"}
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
    registry_with_web_search: ToolRegistrySnapshot,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    from app.tools.native.web_search import create_web_search_tool

    tool = create_web_search_tool()

    with pytest.raises(MissingSettingsError) as exc_info:
        tool.invoke({"query": "南京天气"})

    assert exc_info.value.missing == ("TAVILY_API_KEY",)


@pytest.mark.asyncio
async def test_tool_loader_marks_failed_mcp_provider_error(
    registry: ToolRegistrySnapshot,
    tmp_path,
) -> None:
    registry_path = tmp_path / "current.json"
    registry_path.write_text(registry.model_dump_json(), encoding="utf-8")

    failure = McpProviderFailure("dlubal-rfem-mcp_server", "connection refused")
    with patch(
        "app.agent.tool_loader.load_mcp_tools",
        new=AsyncMock(return_value=([], [failure])),
    ):
        tools = await load_tool_inventory(registry, registry_path=registry_path)

    updated = ToolRegistrySnapshot.model_validate_json(
        registry_path.read_text(encoding="utf-8")
    )
    provider = updated.providers[0]
    assert tools == []
    assert provider.status == "error"
    assert provider.endpoint is None
    assert provider.error == "connection refused"
    assert updated.revision == registry.revision + 1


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
