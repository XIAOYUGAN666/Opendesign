from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from langchain_mcp_adapters.client import MultiServerMCPClient


FORBIDDEN_SERVER_FIELDS = {"command", "cwd", "env", "port", "process", "endpointRegistry"}


class McpServerConfigError(ValueError):
    pass


def missing_mcp_interrupt_value(server_name: str) -> dict[str, object]:
    return {
        "type": "missing_mcp_server_config",
        "server": server_name,
        "required_action": "install_start_or_authorize_mcp_server",
        "resume_payload": {
            "transport": "http",
            "url": "http://127.0.0.1:<port>/mcp",
        },
    }


def read_mcp_server_config(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    servers = data.get("servers", {})
    if not isinstance(servers, dict):
        raise McpServerConfigError("servers must be an object")

    config: dict[str, dict[str, str]] = {}
    for name, raw in servers.items():
        if not isinstance(raw, dict):
            raise McpServerConfigError(f"{name} config must be an object")
        forbidden = FORBIDDEN_SERVER_FIELDS.intersection(raw)
        if forbidden:
            raise McpServerConfigError(f"{name} contains forbidden process fields: {sorted(forbidden)}")
        if raw.get("enabled") is False:
            continue
        transport = raw.get("transport")
        url = raw.get("url")
        if transport != "http" or not isinstance(url, str) or not url.endswith("/mcp"):
            raise McpServerConfigError(f"{name} must provide official http /mcp config")
        config[str(name)] = {"transport": "http", "url": url}
    return config


async def load_mcp_tools(server_config: dict[str, dict[str, str]]) -> list[Any]:
    if not server_config:
        return []
    client = MultiServerMCPClient(server_config)
    return list(await client.get_tools())
