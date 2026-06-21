from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from langchain_tavily import TavilySearch

from app.agent.tool_loader import build_mcp_server_config, load_enabled_tools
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
                    "name": "dlubal_rfem.get_active_model_info",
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
                    "name": "dlubal_rfem.run_rfem_script",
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
async def test_tool_loader_filters_individually_disabled_mcp_tools(
    registry: ToolRegistrySnapshot,
) -> None:
    enabled = SimpleNamespace(name="dlubal_rfem.get_active_model_info")
    disabled = SimpleNamespace(name="dlubal_rfem.run_rfem_script")
    with patch("app.agent.tool_loader.TavilySearch", autospec=True) as tavily_type:
        tavily = tavily_type.return_value
        with patch(
            "app.agent.tool_loader.load_mcp_tools",
            new=AsyncMock(return_value=([enabled, disabled], [])),
        ):
            tools = await load_enabled_tools(registry)

    assert tools == [tavily, enabled]


@pytest.mark.asyncio
async def test_tool_loader_constructs_official_tavily_without_options(
    registry: ToolRegistrySnapshot,
) -> None:
    with patch("app.agent.tool_loader.TavilySearch", autospec=True) as tavily_type:
        tavily = tavily_type.return_value
        with patch(
            "app.agent.tool_loader.load_mcp_tools",
            new=AsyncMock(return_value=([], [])),
        ):
            tools = await load_enabled_tools(registry)

    tavily_type.assert_called_once_with()
    assert tools == [tavily]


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
