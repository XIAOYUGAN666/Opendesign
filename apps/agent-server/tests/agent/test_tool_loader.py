from __future__ import annotations

import pytest

from app.agent.tool_loader import build_mcp_server_config, load_enabled_tools
from app.tool_registry.schema import ToolRegistrySnapshot


def make_registry() -> ToolRegistrySnapshot:
    return ToolRegistrySnapshot.model_validate(
        {
            "revision": 3,
            "updatedAt": "2026-06-17T00:00:00Z",
            "providers": [
                {
                    "id": "dlubal-rfem",
                    "kind": "mcp",
                    "status": "running",
                    "endpoint": "http://127.0.0.1:8765/mcp",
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
                    "provider": "dlubal-rfem",
                    "kind": "mcp",
                    "risk": "read",
                    "enabled": True,
                    "description": "Read active RFEM model metadata.",
                    "interrupt": {
                        "required": False,
                        "allowedDecisions": [],
                        "description": "Read-only RFEM model inspection.",
                    },
                }
            ],
        }
    )


def test_build_mcp_server_config_uses_running_mcp_providers() -> None:
    config = build_mcp_server_config(make_registry())

    assert config == {
        "dlubal-rfem": {
            "transport": "http",
            "url": "http://127.0.0.1:8765/mcp",
        }
    }


@pytest.mark.asyncio
async def test_load_enabled_tools_returns_empty_when_no_mcp_providers() -> None:
    registry = ToolRegistrySnapshot.model_validate(
        {
            "revision": 4,
            "updatedAt": "2026-06-17T00:00:00Z",
            "providers": [],
            "tools": [],
        }
    )

    tools = await load_enabled_tools(registry)

    assert tools == []
