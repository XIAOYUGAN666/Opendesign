from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient

from app.integrations.mcp.naming import canonicalize_mcp_tool
from app.platform.config import AppSettings

_MCP_CLIENT_CONTROL_KEYS = {
    "enabled",
    "retries",
    "timeout_seconds",
    "backoff_seconds",
    "tool",
    "tool_args",
    "default_args",
}


def configured_mcp_server_names(settings: AppSettings) -> list[str]:
    return [name for name in settings.mcp_servers if isinstance(name, str)]


def default_enabled_mcp_server_names(settings: AppSettings) -> list[str]:
    return [
        name
        for name, raw in settings.mcp_servers.items()
        if isinstance(raw, dict) and bool(raw.get("enabled", True))
    ]


def resolve_mcp_server_name(settings: AppSettings, server_name: str) -> str | None:
    requested = str(server_name or "").strip()
    if not requested:
        return None
    if requested in settings.mcp_servers:
        return requested
    requested_lower = requested.lower()
    for configured in settings.mcp_servers:
        if configured.lower() == requested_lower:
            return configured
    return None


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


async def load_mcp_tools_from_client_config(
    client_servers: Mapping[str, Mapping[str, Any]],
) -> list[BaseTool]:
    if not client_servers:
        return []
    client = MultiServerMCPClient(dict(client_servers))
    tools: list[BaseTool] = []
    for server_name in client_servers:
        server_tools = await client.get_tools(server_name=server_name)
        tools.extend(
            canonicalize_mcp_tool(tool, server_name)
            for tool in server_tools
            if isinstance(tool, BaseTool)
        )
    return tools


async def load_mcp_tools(
    settings: AppSettings,
    *,
    force_enabled_names: Iterable[str] = (),
) -> list[BaseTool]:
    client_servers = build_mcp_client_servers(
        settings.mcp_servers,
        force_enabled_names=force_enabled_names,
    )
    return await load_mcp_tools_from_client_config(client_servers)
