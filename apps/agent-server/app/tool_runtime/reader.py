from __future__ import annotations

import json
import os
from pathlib import Path
from collections.abc import Callable
from typing import Any

from pydantic import ValidationError

from app.tool_runtime.schema import ToolRuntimeState


class ToolRuntimeStateReadError(RuntimeError):
    pass


def default_tool_runtime_state_path() -> Path:
    configured = os.environ.get("OPENDESIGN_TOOL_RUNTIME_STATE_PATH")
    if configured:
        return Path(os.path.expandvars(configured)).expanduser()

    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "OpenDesign" / "tool-runtime-state" / "current.json"

    return Path.home() / ".opendesign" / "tool-runtime-state" / "current.json"


def read_tool_runtime_state(path: str | Path | None = None) -> ToolRuntimeState:
    state_path = _resolve_path(path, default_tool_runtime_state_path)
    if not state_path.exists():
        return _default_tool_runtime_state()

    try:
        raw: Any = json.loads(state_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ToolRuntimeStateReadError(
            f"Invalid tool runtime state JSON: {state_path}"
        ) from error
    except OSError as error:
        raise ToolRuntimeStateReadError(
            f"Failed to read tool runtime state: {state_path}"
        ) from error

    try:
        return ToolRuntimeState.model_validate(raw)
    except ValidationError as error:
        raise ToolRuntimeStateReadError(
            f"Invalid tool runtime state schema: {state_path}"
        ) from error


def _default_tool_runtime_state() -> ToolRuntimeState:
    return ToolRuntimeState.model_validate(
        {
            "version": 1,
            "revision": 1,
            "providers": [
                {
                    "providerId": "opendesign-system",
                    "status": "running",
                    "sessionMode": "stateless",
                }
            ],
            "tools": [
                {
                    "toolName": "read_system_status",
                    "capabilityId": "system_status",
                    "providerId": "opendesign-system",
                    "action": "read",
                    "risks": ["read"],
                    "enabled": True,
                    "execution": "server",
                    "ui": {"placement": "hidden"},
                },
                {
                    "toolName": "web_search",
                    "capabilityId": "web_search",
                    "providerId": "opendesign-system",
                    "action": "search",
                    "risks": ["external_effect"],
                    "enabled": False,
                    "execution": "server",
                    "ui": {"placement": "toolbar"},
                },
            ],
        }
    )


def _resolve_path(
    path: str | Path | None,
    default_factory: Callable[[], Path],
) -> Path:
    if path is None:
        return default_factory()
    return Path(os.path.expandvars(str(path))).expanduser()
