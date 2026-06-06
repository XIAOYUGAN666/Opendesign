from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from app.mcp_connectors.models import ConnectorManifest, ConnectorUserConfig


def default_connector_config_path() -> Path:
    raw = os.environ.get("OPENDESIGN_MCP_CONNECTORS_CONFIG", "").strip()
    if raw:
        return Path(raw)
    app_data = os.environ.get("APPDATA", "").strip()
    if app_data:
        return Path(app_data) / "OpenDesign" / "mcp-connectors.json"
    repo_root = Path(__file__).resolve().parents[3]
    return repo_root / ".run" / "mcp" / "connectors.json"


class ConnectorConfigStore:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else default_connector_config_path()

    def load_all_raw(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"connectors": {}}
        parsed = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(parsed, dict):
            raise ValueError(f"{self.path} must contain a JSON object.")
        connectors = parsed.get("connectors", {})
        if not isinstance(connectors, dict):
            raise ValueError(f"{self.path} connectors must be a JSON object.")
        return {"connectors": connectors}

    def load(
        self,
        connector_id: str,
        manifest: ConnectorManifest,
    ) -> ConnectorUserConfig:
        raw = self.load_all_raw()["connectors"].get(connector_id)
        if raw is not None and not isinstance(raw, dict):
            raise ValueError(f"Connector config for {connector_id} must be an object.")
        return ConnectorUserConfig.from_manifest(manifest, raw)

    def save(self, config: ConnectorUserConfig) -> ConnectorUserConfig:
        data = self.load_all_raw()
        connectors = dict(data.get("connectors") or {})
        connectors[config.id] = config.to_json()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps({"connectors": connectors}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return config

