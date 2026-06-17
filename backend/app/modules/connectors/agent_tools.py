from __future__ import annotations

import asyncio
from collections.abc import Awaitable
from pathlib import Path
from typing import Any

from langchain_core.tools import BaseTool

from app.integrations.mcp import (
    MCP_ENABLED_SERVERS_STATE_KEY,
    is_mcp_tool_name,
    load_mcp_tools_from_client_config,
)
from app.integrations.mcp.naming import canonicalize_mcp_tool
from app.platform.config import AppSettings, load_mcp_servers_config


def state_mcp_snapshot(state: dict[str, Any] | None) -> dict[str, Any]:
    raw = (state or {}).get("mcp")
    if isinstance(raw, dict):
        return raw
    legacy_servers = (state or {}).get(MCP_ENABLED_SERVERS_STATE_KEY) or []
    return {
        "enabled_connectors": [str(name) for name in legacy_servers],
        "enabled_tools": [],
        "catalog_revision": "legacy",
    }


async def load_tools_for_connectors(
    settings: AppSettings,
    connector_ids: list[str],
) -> list[BaseTool]:
    _ = settings
    from app.modules.connectors.discovery import mcp_client_connection_config
    from app.modules.connectors.service import mcp_runtime_service

    service = mcp_runtime_service()
    client_servers: dict[str, dict[str, Any]] = {}
    for connector_id in connector_ids:
        try:
            client_servers[connector_id] = mcp_client_connection_config(
                service.client_config(connector_id)
            )
        except KeyError:
            continue
    return await load_mcp_tools_from_client_config(client_servers)


async def load_tools_for_thread(settings: AppSettings, thread_id: str) -> list[BaseTool]:
    _ = settings
    from app.modules.connectors.service import mcp_runtime_service

    client_servers = mcp_runtime_service().langchain_mcp_client_config(thread_id)
    return await load_mcp_tools_from_client_config(client_servers)


def _run_coroutine_with_blockbuster_skip(awaitable: Awaitable[Any]) -> Any:
    skip_var = None
    skip_token = None
    try:
        from blockbuster.blockbuster import blockbuster_skip

        skip_var = blockbuster_skip
        skip_token = skip_var.set(True)
    except Exception:
        skip_var = None
        skip_token = None
    try:
        return asyncio.run(awaitable)
    finally:
        if skip_var is not None and skip_token is not None:
            skip_var.reset(skip_token)


def _load_tools_for_connectors_sync(
    settings: AppSettings,
    connector_ids: tuple[str, ...],
) -> list[BaseTool]:
    return _run_coroutine_with_blockbuster_skip(
        load_tools_for_connectors(settings, list(connector_ids))
    )


async def _load_tools_for_connectors_off_loop(
    settings: AppSettings,
    connector_ids: tuple[str, ...],
) -> list[BaseTool]:
    return await asyncio.to_thread(
        _load_tools_for_connectors_sync,
        settings,
        connector_ids,
    )


class McpToolProvider:
    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        self._cache: dict[tuple[tuple[str, ...], str], list[BaseTool]] = {}
        self._mcp_config_signature: tuple[str, int | None] | None = None

    async def tools_for_state(self, state: dict[str, Any] | None) -> list[BaseTool]:
        await asyncio.to_thread(self._refresh_mcp_servers_if_needed)
        snapshot = state_mcp_snapshot(state)
        server_names = tuple(
            str(name).strip()
            for name in snapshot.get("enabled_connectors") or []
            if str(name).strip()
        )
        if not server_names:
            return []
        cache_key = (server_names, str(snapshot.get("catalog_revision") or "legacy"))
        if cache_key not in self._cache:
            loaded_tools = await _load_tools_for_connectors_off_loop(
                self.settings,
                server_names,
            )
            self._cache[cache_key] = [
                self._canonicalize_loaded_tool(tool, server_names) for tool in loaded_tools
            ]
        enabled_tools = {
            str(name) for name in snapshot.get("enabled_tools") or [] if str(name).strip()
        }
        tools = list(self._cache[cache_key])
        if enabled_tools:
            tools = [tool for tool in tools if getattr(tool, "name", "") in enabled_tools]
        return tools

    def _canonicalize_loaded_tool(
        self,
        tool: BaseTool,
        server_names: tuple[str, ...],
    ) -> BaseTool:
        if is_mcp_tool_name(str(getattr(tool, "name", "") or "")):
            return tool
        metadata = dict(getattr(tool, "metadata", None) or {})
        connector_id = metadata.get("connector_id") or metadata.get("mcp_server")
        if not connector_id and len(server_names) == 1:
            connector_id = server_names[0]
        if isinstance(connector_id, str) and connector_id.strip():
            return canonicalize_mcp_tool(tool, connector_id.strip())
        return tool

    def _refresh_mcp_servers_if_needed(self) -> None:
        path = getattr(self.settings, "mcp_config_path", None)
        if path is None:
            return
        config_path = Path(path)
        try:
            mtime_ns: int | None = config_path.stat().st_mtime_ns
        except FileNotFoundError:
            mtime_ns = None
        signature = (str(config_path), mtime_ns)
        if signature == self._mcp_config_signature:
            return
        self.settings.mcp_servers = load_mcp_servers_config(config_path)
        self._cache.clear()
        self._mcp_config_signature = signature


def build_mcp_control_tools(*args: Any, **kwargs: Any) -> list[BaseTool]:
    return []
