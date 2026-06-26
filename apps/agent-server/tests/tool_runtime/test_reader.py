from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.tool_runtime.reader import (
    ToolRuntimeStateReadError,
    default_tool_runtime_state_path,
    read_tool_runtime_state,
)


def valid_runtime_state() -> dict[str, object]:
    return {
        "version": 1,
        "revision": 3,
        "providers": [
            {
                "providerId": "dlubal-rfem-mcp_server",
                "status": "running",
                "message": "ready",
            }
        ],
        "tools": [
            {
                "toolName": "dlubal_rfem_get_active_model_info",
                "capabilityId": "rfem_software",
                "providerId": "dlubal-rfem-mcp_server",
                "action": "read",
                "risks": ["read"],
                "enabled": True,
                "execution": "mcp",
                "ui": {"placement": "panel"},
            }
        ],
    }


def write_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_reads_tool_runtime_state_from_explicit_env_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "tool-runtime-state" / "current.json"
    write_json(path, valid_runtime_state())
    monkeypatch.setenv("OPENDESIGN_TOOL_RUNTIME_STATE_PATH", str(path))

    state = read_tool_runtime_state()

    assert default_tool_runtime_state_path() == path
    assert state.revision == 3
    assert state.tools[0].capabilityId == "rfem_software"


def test_tool_runtime_state_appdata_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("OPENDESIGN_TOOL_RUNTIME_STATE_PATH", raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    path = tmp_path / "OpenDesign" / "tool-runtime-state" / "current.json"
    write_json(path, valid_runtime_state())

    state = read_tool_runtime_state()

    assert default_tool_runtime_state_path() == path
    assert state.running_provider_ids() == {"dlubal-rfem-mcp_server"}


def test_missing_tool_runtime_state_uses_safe_default(tmp_path: Path) -> None:
    state = read_tool_runtime_state(tmp_path / "missing.json")

    web_search = next(tool for tool in state.tools if tool.toolName == "web_search")
    assert state.running_provider_ids() == {"opendesign-system"}
    assert web_search.enabled is False


def test_invalid_tool_runtime_json_fails_startup(tmp_path: Path) -> None:
    path = tmp_path / "current.json"
    path.write_text("{not json", encoding="utf-8")

    with pytest.raises(ToolRuntimeStateReadError, match="Invalid tool runtime state JSON"):
        read_tool_runtime_state(path)


def test_tool_runtime_schema_validation_failure_fails_startup(tmp_path: Path) -> None:
    invalid = valid_runtime_state()
    del invalid["tools"][0]["capabilityId"]  # type: ignore[index]
    path = tmp_path / "current.json"
    write_json(path, invalid)

    with pytest.raises(ToolRuntimeStateReadError, match="Invalid tool runtime state schema"):
        read_tool_runtime_state(path)
