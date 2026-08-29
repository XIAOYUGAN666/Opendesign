from __future__ import annotations

import asyncio
import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from langchain_mcp_adapters.client import MultiServerMCPClient

SUPPORTED_TRANSPORTS = frozenset({"http", "sse"})
LEGACY_CONNECTOR_INSTANCE_ID = "dlubal_rfem"
CONNECTOR_INSTANCE_ID_PATTERN = re.compile(r"^ci_[0-9a-f]{32}$")
UNSUPPORTED_SERVER_FIELDS = frozenset(
    {
        "command",
        "args",
        "env",
        "headers",
        "auth",
        "oauth",
        "allowedTools",
        "disabledTools",
    }
)


@dataclass(frozen=True)
class RuntimeMCPServerConfig:
    connector_instance_id: str
    transport: str
    url: str


@dataclass(frozen=True)
class RuntimeMCPConfigSnapshot:
    path: Path
    mtime_ns: int | None
    servers: tuple[RuntimeMCPServerConfig, ...]
    errors: tuple[str, ...] = ()


def default_mcp_config_path() -> Path:
    return Path(__file__).parents[4] / ".mcp.json"


def create_local_mcp_http_client(
    *,
    headers: dict[str, str] | None = None,
    timeout: httpx.Timeout | None = None,
    auth: httpx.Auth | None = None,
) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        headers=headers,
        timeout=timeout,
        auth=auth,
        trust_env=False,
    )


def _is_loopback_http_url(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme != "http":
        return False
    return (parsed.hostname or "").lower() in {"127.0.0.1", "localhost"}


def _validate_server(
    *,
    name: str,
    raw: Any,
) -> tuple[RuntimeMCPServerConfig | None, str | None]:
    if (
        name != LEGACY_CONNECTOR_INSTANCE_ID
        and CONNECTOR_INSTANCE_ID_PATTERN.fullmatch(name) is None
    ):
        return None, (
            f"MCP server {name!r} must use a stable connector instance ID "
            "matching ci_[0-9a-f]{32}"
        )

    if not isinstance(raw, dict):
        return None, f"MCP server {name!r} must be an object"

    unsupported = sorted(UNSUPPORTED_SERVER_FIELDS.intersection(raw))
    if unsupported:
        return None, (
            f"MCP server {name!r} uses unsupported fields: "
            f"{', '.join(unsupported)}"
        )

    raw_transport = raw.get("transport", raw.get("type"))
    if not isinstance(raw_transport, str):
        return None, f"MCP server {name!r} must define type or transport"
    transport = raw_transport.lower()
    if transport not in SUPPORTED_TRANSPORTS:
        return None, (
            f"MCP server {name!r} uses unsupported transport {raw_transport!r}"
        )

    raw_url = raw.get("url")
    if not isinstance(raw_url, str) or not raw_url:
        return None, f"MCP server {name!r} must define a non-empty url"
    if not _is_loopback_http_url(raw_url):
        return None, f"MCP server {name!r} must use a loopback http URL"

    return (
        RuntimeMCPServerConfig(
            connector_instance_id=name,
            transport=transport,
            url=raw_url,
        ),
        None,
    )


def load_runtime_mcp_config(path: Path) -> RuntimeMCPConfigSnapshot:
    if not path.exists():
        return RuntimeMCPConfigSnapshot(path=path, mtime_ns=None, servers=())

    mtime_ns = path.stat().st_mtime_ns
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        return RuntimeMCPConfigSnapshot(
            path=path,
            mtime_ns=mtime_ns,
            servers=(),
            errors=(f"Invalid MCP config JSON in {path}: {error}",),
        )

    servers_payload = payload.get("mcpServers") if isinstance(payload, dict) else None
    if not isinstance(servers_payload, dict):
        return RuntimeMCPConfigSnapshot(
            path=path,
            mtime_ns=mtime_ns,
            servers=(),
            errors=(f"MCP config {path} must contain object field 'mcpServers'",),
        )

    servers: list[RuntimeMCPServerConfig] = []
    errors: list[str] = []
    for name, raw_server in servers_payload.items():
        server, error = _validate_server(name=str(name), raw=raw_server)
        if error is not None:
            errors.append(error)
            continue
        if server is not None:
            servers.append(server)

    return RuntimeMCPConfigSnapshot(
        path=path,
        mtime_ns=mtime_ns,
        servers=tuple(servers),
        errors=tuple(errors),
    )


class RuntimeMCPConfigSource:
    def __init__(
        self,
        *,
        path: Path | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self.path = path or default_mcp_config_path()
        self.logger = logger or logging.getLogger(__name__)
        self._snapshot: RuntimeMCPConfigSnapshot | None = None

    def get_snapshot(self) -> RuntimeMCPConfigSnapshot:
        current_mtime = self.path.stat().st_mtime_ns if self.path.exists() else None
        if self._snapshot is not None and self._snapshot.mtime_ns == current_mtime:
            return self._snapshot

        snapshot = load_runtime_mcp_config(self.path)
        for error in snapshot.errors:
            self.logger.warning("%s", error)
        if any(
            server.connector_instance_id == LEGACY_CONNECTOR_INSTANCE_ID
            for server in snapshot.servers
        ):
            self.logger.warning(
                "Using legacy MCP server key %r; Desktop should migrate it to a "
                "stable connector instance ID",
                LEGACY_CONNECTOR_INSTANCE_ID,
            )
        if snapshot.mtime_ns is None:
            self.logger.info("No runtime MCP config found at %s", snapshot.path)
        self._snapshot = snapshot
        return snapshot

    async def aget_snapshot(self) -> RuntimeMCPConfigSnapshot:
        return await asyncio.to_thread(self.get_snapshot)


def build_mcp_server_config(server: RuntimeMCPServerConfig) -> dict[str, Any]:
    return {
        "transport": server.transport,
        "url": server.url,
        "httpx_client_factory": create_local_mcp_http_client,
    }


def create_runtime_mcp_client(
    connections: dict[str, dict[str, Any]],
) -> MultiServerMCPClient:
    return MultiServerMCPClient(
        connections,
        tool_name_prefix=True,
        handle_tool_errors=True,
    )
