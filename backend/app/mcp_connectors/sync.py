from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from app.mcp_connectors.models import ConnectorManifest, ConnectorUserConfig


def default_mcp_config_path() -> Path:
    raw = os.environ.get("OPENDESIGN_MCP_CONFIG_PATH", "").strip()
    if raw:
        return Path(raw)
    return Path(__file__).resolve().parents[2] / "mcp.json"


def read_mcp_config(path: str | Path | None = None) -> dict[str, Any]:
    target = Path(path) if path is not None else default_mcp_config_path()
    if not target.exists():
        return {"mcpServers": {}}
    parsed = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(parsed, dict):
        raise ValueError(f"{target} must contain a JSON object.")
    raw_servers = parsed.get("mcpServers", {})
    if not isinstance(raw_servers, dict):
        raise ValueError(f"{target} mcpServers must be a JSON object.")
    return {"mcpServers": dict(raw_servers)}


def sync_connector_to_mcp_json(
    manifest: ConnectorManifest,
    config: ConnectorUserConfig,
    path: str | Path | None = None,
) -> dict[str, Any]:
    target = Path(path) if path is not None else default_mcp_config_path()
    data = read_mcp_config(target)
    servers = dict(data["mcpServers"])
    servers[manifest.id] = {
        "url": manifest.mcp_url(config),
        "transport": "http",
        "enabled": config.enabled,
        "timeout_seconds": manifest.timeout_seconds,
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {"mcpServers": servers}
    target.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return payload

