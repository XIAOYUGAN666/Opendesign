from __future__ import annotations

import json
import os
import tempfile
from datetime import UTC, datetime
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


def mark_mcp_provider_failed(path: str | Path, provider_id: str, error: str) -> None:
    registry_path = Path(path)
    registry = read_tool_registry(registry_path)
    provider = next(
        (provider for provider in registry.providers if provider.id == provider_id),
        None,
    )
    if provider is None:
        return

    provider.status = "error"
    provider.endpoint = None
    provider.error = error
    registry.revision += 1
    registry.updatedAt = datetime.now(UTC).isoformat()
    write_tool_registry(registry_path, registry)


def write_tool_registry(path: Path, registry: ToolRegistrySnapshot) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=path.parent,
            delete=False,
        ) as temp:
            temp_path = temp.name
            temp.write(registry.model_dump_json(indent=2, by_alias=True))
            temp.write("\n")
            temp.flush()
            os.fsync(temp.fileno())
        os.replace(temp_path, path)
    finally:
        if temp_path is not None and os.path.exists(temp_path):
            os.unlink(temp_path)
