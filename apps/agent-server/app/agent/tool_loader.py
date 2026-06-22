from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from langchain_tavily import TavilySearch

from app.mcp.client import load_mcp_tools
from app.tool_registry.reader import mark_mcp_provider_failed
from app.tool_registry.schema import ToolRegistrySnapshot


def build_mcp_server_config(registry: ToolRegistrySnapshot) -> dict[str, dict[str, str]]:
    config: dict[str, dict[str, str]] = {}
    for provider in registry.enabled_mcp_providers():
        config[provider.id] = {
            "transport": "http",
            "url": str(provider.endpoint),
        }
    return config


async def load_enabled_tools(
    registry: ToolRegistrySnapshot,
    registry_path: str | Path | None = None,
) -> list[Any]:
    mcp_config = build_mcp_server_config(registry)
    mcp_tools, failures = await load_mcp_tools(mcp_config)
    enabled_mcp_tool_names = registry.enabled_mcp_tool_names()
    mcp_tools = [
        tool
        for tool in mcp_tools
        if getattr(tool, "name", None) in enabled_mcp_tool_names
    ]
    logger = logging.getLogger("agent.tools")
    for failure in failures:
        logger.warning(
            "mcp_provider_failed",
            extra={"provider_id": failure.provider_id, "error": failure.error},
        )
        if registry_path is not None:
            try:
                mark_mcp_provider_failed(
                    registry_path,
                    failure.provider_id,
                    failure.error,
                )
            except Exception as exc:
                logger.warning(
                    "mcp_provider_status_update_failed",
                    extra={
                        "provider_id": failure.provider_id,
                        "error": str(exc),
                    },
                )
    return [TavilySearch(), *mcp_tools]
