from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.capability_runtime.reader import (
    CapabilityRegistryReadError,
    default_capability_registry_path,
    read_capability_registry,
)


def valid_registry() -> dict[str, object]:
    return {
        "version": 1,
        "capabilities": [
            {
                "capabilityId": "rfem_software",
                "providerId": "dlubal-rfem-mcp_server",
                "domain": "engineering_software",
                "resourceType": "desktop_software",
                "actions": ["read", "create", "update", "execute"],
                "risks": ["read", "write", "external_effect"],
                "execution": "mcp",
                "profiles": {"software": "rfem"},
            }
        ],
    }


def write_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_reads_capability_registry_from_explicit_env_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "capability-registry" / "current.json"
    write_json(path, valid_registry())
    monkeypatch.setenv("OPENDESIGN_CAPABILITY_REGISTRY_PATH", str(path))

    registry = read_capability_registry()

    assert default_capability_registry_path() == path
    assert registry.capabilities[0].capabilityId == "rfem_software"
    assert registry.capabilities[0].profiles["software"] == "rfem"


def test_capability_registry_appdata_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("OPENDESIGN_CAPABILITY_REGISTRY_PATH", raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    path = tmp_path / "OpenDesign" / "capability-registry" / "current.json"
    write_json(path, valid_registry())

    registry = read_capability_registry()

    assert default_capability_registry_path() == path
    assert registry.capabilities[0].providerId == "dlubal-rfem-mcp_server"


def test_missing_capability_registry_uses_safe_default(tmp_path: Path) -> None:
    registry = read_capability_registry(tmp_path / "missing.json")

    assert registry.by_id("system_status").providerId == "opendesign-system"
    assert registry.by_id("web_search").domain == "web"


def test_invalid_capability_registry_json_fails_startup(tmp_path: Path) -> None:
    path = tmp_path / "current.json"
    path.write_text("{not json", encoding="utf-8")

    with pytest.raises(CapabilityRegistryReadError, match="Invalid capability registry JSON"):
        read_capability_registry(path)


def test_capability_registry_schema_validation_failure_fails_startup(
    tmp_path: Path,
) -> None:
    invalid = valid_registry()
    del invalid["capabilities"][0]["capabilityId"]  # type: ignore[index]
    path = tmp_path / "current.json"
    write_json(path, invalid)

    with pytest.raises(CapabilityRegistryReadError, match="Invalid capability registry schema"):
        read_capability_registry(path)
