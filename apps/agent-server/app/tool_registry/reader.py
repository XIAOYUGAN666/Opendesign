from __future__ import annotations

import json
import os
from pathlib import Path

from app.tool_registry.schema import ToolRegistrySnapshot


def default_registry_path() -> Path:
    configured = os.environ.get("OPENDESIGN_TOOL_REGISTRY_PATH")
    if configured:
        return Path(os.path.expandvars(configured)).expanduser()

    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "OpenDesign" / "tool-registry" / "current.json"

    return Path.home() / ".opendesign" / "tool-registry" / "current.json"


def read_tool_registry(path: str | Path | None = None) -> ToolRegistrySnapshot:
    registry_path = Path(path) if path is not None else default_registry_path()
    raw = json.loads(registry_path.read_text(encoding="utf-8"))
    return ToolRegistrySnapshot.model_validate(raw)
