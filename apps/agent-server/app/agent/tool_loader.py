from __future__ import annotations

from typing import Any

from app.mcp.client import load_mcp_tools
from app.tool_registry.schema import ToolRegistrySnapshot


def build_mcp_server_config(registry: ToolRegistrySnapshot) -> dict[str, dict[str, str]]:
    config: dict[str, dict[str, str]] = {}
    for provider in registry.enabled_mcp_providers():
        config[provider.id] = {
            "transport": "http",
            "url": str(provider.endpoint),
        }
    return config


async def load_enabled_tools(registry: ToolRegistrySnapshot) -> list[Any]:
    mcp_config = build_mcp_server_config(registry)
    return await load_mcp_tools(mcp_config)
