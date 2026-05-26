from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient

from app.agent.tool_policy import wrap_rfem_tool_for_approval
from app.runtime.config import AppSettings

_MCP_CLIENT_CONTROL_KEYS = {
    "enabled",
    "retries",
    "timeout_seconds",
    "backoff_seconds",
    "tool",
    "tool_args",
    "default_args",
}


def build_mcp_client_servers(
    mcp_servers: dict[str, dict[str, Any]],
    *,
    force_enabled_names: Iterable[str] = (),
) -> dict[str, dict[str, Any]]:
    client_servers: dict[str, dict[str, Any]] = {}
    forced = {name.lower() for name in force_enabled_names}
    for name, raw in mcp_servers.items():
        if not isinstance(raw, dict):
            continue
        if not bool(raw.get("enabled", True)) and name.lower() not in forced:
            continue
        client_servers[name] = {
            key: value
            for key, value in raw.items()
            if key not in _MCP_CLIENT_CONTROL_KEYS and value is not None
        }
    return client_servers


async def load_mcp_tools(
    settings: AppSettings,
    *,
    force_enabled_names: Iterable[str] = (),
) -> list[BaseTool]:
    client_servers = build_mcp_client_servers(
        settings.mcp_servers,
        force_enabled_names=force_enabled_names,
    )
    if not client_servers:
        return []
    client = MultiServerMCPClient(client_servers)
    tools = await client.get_tools()
    return [wrap_rfem_tool_for_approval(tool) for tool in tools if isinstance(tool, BaseTool)]
