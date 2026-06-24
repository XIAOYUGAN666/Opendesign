from __future__ import annotations

import json
import os
from pathlib import Path
from collections.abc import Callable
from typing import Any

from pydantic import ValidationError

from app.capability_runtime.schema import CapabilityRegistry


class CapabilityRegistryReadError(RuntimeError):
    pass


def default_capability_registry_path() -> Path:
    configured = os.environ.get("OPENDESIGN_CAPABILITY_REGISTRY_PATH")
    if configured:
        return Path(os.path.expandvars(configured)).expanduser()

    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "OpenDesign" / "capability-registry" / "current.json"

    return Path.home() / ".opendesign" / "capability-registry" / "current.json"


def read_capability_registry(path: str | Path | None = None) -> CapabilityRegistry:
    registry_path = _resolve_path(path, default_capability_registry_path)
    if not registry_path.exists():
        raise CapabilityRegistryReadError(
            f"Capability registry file does not exist: {registry_path}"
        )

    try:
        raw: Any = json.loads(registry_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise CapabilityRegistryReadError(
            f"Invalid capability registry JSON: {registry_path}"
        ) from error
    except OSError as error:
        raise CapabilityRegistryReadError(
            f"Failed to read capability registry: {registry_path}"
        ) from error

    try:
        return CapabilityRegistry.model_validate(raw)
    except ValidationError as error:
        raise CapabilityRegistryReadError(
            f"Invalid capability registry schema: {registry_path}"
        ) from error


def _resolve_path(
    path: str | Path | None,
    default_factory: Callable[[], Path],
) -> Path:
    if path is None:
        return default_factory()
    return Path(os.path.expandvars(str(path))).expanduser()
