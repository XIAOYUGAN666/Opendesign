"""
模型上下文协议（MCP）集成模块。

管理 MCP 服务器的生命周期、配置和状态。提供解析工具名称、
从外部 MCP 服务器加载工具的功能，并包含了内置的控制工具（如 `mcp_connect`、`mcp_list_servers`），
允许 Agent 动态地与这些服务器进行交互和连接。
"""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Awaitable, Iterable
from pathlib import Path
from typing import Any

from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import InjectedState, ToolRuntime
from langgraph.types import Command
from typing_extensions import Annotated

from app.platform.config import AppSettings, load_mcp_servers_config

MCP_CONNECT_TOOL_NAME = "mcp_connect"
MCP_LIST_SERVERS_TOOL_NAME = "mcp_list_servers"
MCP_TOOL_NAME_PREFIX = "mcp__"
MCP_ENABLED_SERVERS_STATE_KEY = "mcp_enabled_servers"

_MCP_CLIENT_CONTROL_KEYS = {
    "enabled",
    "retries",
    "timeout_seconds",
    "backoff_seconds",
    "tool",
    "tool_args",
    "default_args",
}

_MCP_SAFE_NAME_RE = re.compile(r"[^a-zA-Z0-9_-]+")


def normalize_mcp_name(name: str, *, fallback: str = "tool") -> str:
    normalized = _MCP_SAFE_NAME_RE.sub("_", str(name or "").strip()).strip("_").lower()
    return normalized or fallback


def build_mcp_tool_name(server_name: str, tool_name: str) -> str:
    return (
        f"{MCP_TOOL_NAME_PREFIX}"
        f"{normalize_mcp_name(server_name, fallback='server')}__"
        f"{normalize_mcp_name(tool_name, fallback='tool')}"
    )


def parse_mcp_tool_name(name: str) -> tuple[str, str] | None:
    text = str(name or "")
    if not text.startswith(MCP_TOOL_NAME_PREFIX):
        return None
    parts = text.split("__", 2)
    if len(parts) != 3 or not parts[1] or not parts[2]:
        return None
    return parts[1], parts[2]


def is_mcp_tool_name(name: str) -> bool:
    return parse_mcp_tool_name(name) is not None


def canonicalize_mcp_tool(tool: BaseTool, server_name: str) -> BaseTool:
    """
    标准化 MCP 工具的名称与元数据。

    为防止不同 MCP 服务器提供同名工具导致命名冲突，将原始工具名称加上服务器前缀
    （例如将 `search` 转换为 `mcp__github__search`），并将相关追踪信息注入到 metadata 中。
    """
    raw_tool_name = str(getattr(tool, "name", "") or "")
    metadata = dict(getattr(tool, "metadata", None) or {})
    metadata["mcp_server"] = server_name
    metadata["connector_id"] = server_name
    metadata["mcp_tool_name"] = raw_tool_name
    canonical_name = build_mcp_tool_name(server_name, raw_tool_name)
    metadata["canonical_name"] = canonical_name

    if hasattr(tool, "model_copy"):
        copied = tool.model_copy(
            update={
                "name": canonical_name,
                "metadata": metadata,
            }
        )
        if isinstance(copied, BaseTool):
            return copied

    setattr(tool, "name", canonical_name)
    setattr(tool, "metadata", metadata)
    return tool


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


def connected_mcp_server_names(
    settings: AppSettings,
    state: dict[str, Any] | None,
) -> list[str]:
    snapshot = _state_mcp_snapshot(state)
    requested = snapshot.get("enabled_connectors") or []
    connected: list[str] = []
    configured_by_lower = {name.lower(): name for name in settings.mcp_servers}
    for name in requested:
        resolved = configured_by_lower.get(str(name).lower())
        if resolved and resolved not in connected:
            connected.append(resolved)
    return connected


def _state_mcp_snapshot(state: dict[str, Any] | None) -> dict[str, Any]:
    # 兼容性处理：提取当前线程中已启用的 MCP 连接器列表。
    # 必须兼容旧版本的 `mcp_enabled_servers` 状态键值，防止破坏旧的会话。
    raw = (state or {}).get("mcp")
    if isinstance(raw, dict):
        return raw
    legacy_servers = (state or {}).get(MCP_ENABLED_SERVERS_STATE_KEY) or []
    return {
        "enabled_connectors": [str(name) for name in legacy_servers],
        "enabled_tools": [],
        "catalog_revision": "legacy",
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
    tools: list[BaseTool] = []
    for server_name in client_servers:
        server_tools = await client.get_tools(server_name=server_name)
        tools.extend(
            canonicalize_mcp_tool(tool, server_name)
            for tool in server_tools
            if isinstance(tool, BaseTool)
        )
    return tools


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
    if not client_servers:
        return []
    client = MultiServerMCPClient(client_servers)
    tools: list[BaseTool] = []
    for connector_id in connector_ids:
        if connector_id not in client_servers:
            continue
        server_tools = await client.get_tools(server_name=connector_id)
        tools.extend(
            canonicalize_mcp_tool(tool, connector_id)
            for tool in server_tools
            if isinstance(tool, BaseTool)
        )
    return tools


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
    """
    基于运行时状态动态提供 MCP 工具的提供者。

    内部维护了连接器的缓存机制。它会根据当前 `state` 中启用的服务器列表，
    从底层的 MCP Client 动态拉取工具。如果服务器配置发生变更（通过文件时间戳比对），
    会自动失效缓存并重新拉取。
    """
    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        self._cache: dict[tuple[tuple[str, ...], str], list[BaseTool]] = {}
        self._mcp_config_signature: tuple[str, int | None] | None = None

    async def tools_for_state(self, state: dict[str, Any] | None) -> list[BaseTool]:
        await asyncio.to_thread(self._refresh_mcp_servers_if_needed)
        snapshot = _state_mcp_snapshot(state)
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


def build_mcp_control_tools(settings: AppSettings) -> list[BaseTool]:
    def mcp_list_servers(
        state: Annotated[dict[str, Any], InjectedState],
    ) -> str:
        """List configured MCP servers and the servers connected in this thread."""

        connected = set(connected_mcp_server_names(settings, state))
        payload = {
            "servers": [
                {
                    "name": name,
                    "enabled_by_default": bool(raw.get("enabled", True))
                    if isinstance(raw, dict)
                    else False,
                    "connected": name in connected,
                    "transport": raw.get("transport") if isinstance(raw, dict) else None,
                }
                for name, raw in settings.mcp_servers.items()
            ]
        }
        return json.dumps(payload, ensure_ascii=False)

    def mcp_connect(
        server: str,
        state: Annotated[dict[str, Any], InjectedState],
        runtime: ToolRuntime,
    ) -> Command | str:
        """Connect a configured MCP server for this thread."""

        resolved = resolve_mcp_server_name(settings, server)
        if resolved is None:
            available = ", ".join(configured_mcp_server_names(settings)) or "无"
            return f"MCP server 未配置: {server}. 可用 server: {available}"

        snapshot = _state_mcp_snapshot(state)
        snapshot_exists = isinstance((state or {}).get("mcp"), dict)
        existing: list[str] = []
        for name in snapshot.get("enabled_connectors") or []:
            text = str(name).strip()
            if text and text not in existing:
                existing.append(text)
        next_servers = [*existing]
        if resolved not in next_servers:
            next_servers.append(resolved)
        content = f"已连接 MCP server: {resolved}"
        update: dict[str, Any] = {
            MCP_ENABLED_SERVERS_STATE_KEY: next_servers,
            "messages": [
                ToolMessage(
                    content=content,
                    name=MCP_CONNECT_TOOL_NAME,
                    tool_call_id=runtime.tool_call_id or "",
                )
            ],
        }
        if snapshot_exists:
            next_snapshot = dict(snapshot)
            next_snapshot["enabled_connectors"] = next_servers
            update["mcp"] = next_snapshot
        return Command(update=update)

    from langchain_core.tools import StructuredTool

    list_tool = StructuredTool.from_function(
        func=mcp_list_servers,
        name=MCP_LIST_SERVERS_TOOL_NAME,
        description=("List configured MCP servers and whether they are connected in this thread."),
    )
    list_tool.metadata = {
        "source": "mcp_control",
        "readOnlyHint": True,
    }

    connect_tool = StructuredTool.from_function(
        func=mcp_connect,
        name=MCP_CONNECT_TOOL_NAME,
        description=(
            "Connect a configured MCP server by name for this thread before using "
            "that server's dynamically discovered tools."
        ),
    )
    connect_tool.metadata = {
        "source": "mcp_control",
        "readOnlyHint": True,
    }

    return [connect_tool, list_tool]
