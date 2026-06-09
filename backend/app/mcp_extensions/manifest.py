from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, cast

from app.mcp_extensions.models import (
    AuthMode,
    CapabilityDescriptor,
    CapabilityType,
    ConnectorCapabilities,
    ConnectorManifest,
    RiskLevel,
    RuntimeType,
    TransportType,
)

_MANIFEST_DIR = Path(__file__).resolve().parent / "manifests"
_SAFE_NAME_RE = re.compile(r"[^a-zA-Z0-9_-]+")
_RUNTIME_TYPES = {"local", "remote"}
_TRANSPORT_TYPES = {"http", "stdio", "streamable-http"}
_AUTH_MODES = {"none", "local_secret", "bearer", "oauth_reserved"}


class ManifestError(RuntimeError):
    pass


def safe_mcp_name(value: str, fallback: str = "tool") -> str:
    text = _SAFE_NAME_RE.sub("_", str(value or "").strip()).strip("_").lower()
    return text or fallback


def canonical_tool_name(connector_id: str, tool_name: str) -> str:
    return f"mcp__{safe_mcp_name(connector_id, 'connector')}__{safe_mcp_name(tool_name, 'tool')}"


def _read_manifest(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(raw)
    else:
        import yaml

        data = yaml.safe_load(raw)
    if not isinstance(data, dict):
        raise ManifestError(f"{path} must contain an object")
    return data


def _required(data: dict[str, Any], key: str, path: Path) -> Any:
    value = data.get(key)
    if value in (None, ""):
        raise ManifestError(f"{path.name} missing required field: {key}")
    return value


def _literal(
    data: dict[str, Any],
    key: str,
    path: Path,
    allowed: set[str],
) -> str:
    value = str(_required(data, key, path)).strip()
    if value not in allowed:
        expected = ", ".join(sorted(allowed))
        raise ManifestError(f"{path.name} field {key} must be one of: {expected}")
    return value


def _auth_modes(data: dict[str, Any], path: Path) -> list[str]:
    raw = data.get("auth_modes", ["none"])
    if not isinstance(raw, list) or not raw:
        raise ManifestError(f"{path.name} field auth_modes must be a non-empty list")
    result: list[str] = []
    for item in raw:
        value = str(item).strip()
        if value not in _AUTH_MODES:
            expected = ", ".join(sorted(_AUTH_MODES))
            raise ManifestError(f"{path.name} field auth_modes must contain only: {expected}")
        result.append(value)
    return result


def _optional_mapping(data: dict[str, Any], key: str, path: Path) -> dict[str, Any]:
    raw = data.get(key)
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ManifestError(f"{path.name} field {key} must be an object")
    return dict(raw)


def _override_mapping(data: dict[str, Any], key: str, path: Path) -> dict[str, dict[str, Any]]:
    raw = _optional_mapping(data, key, path)
    result: dict[str, dict[str, Any]] = {}
    for name, value in raw.items():
        if not isinstance(value, dict):
            raise ManifestError(f"{path.name} field {key}.{name} must be an object")
        result[str(name)] = dict(value)
    return result


def _capabilities(data: dict[str, Any], path: Path) -> ConnectorCapabilities:
    raw = data.get("capabilities")
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ManifestError(f"{path.name} field capabilities must be an object")
    return ConnectorCapabilities(
        tools=bool(raw.get("tools", True)),
        resources=bool(raw.get("resources", False)),
        prompts=bool(raw.get("prompts", False)),
    )


def load_connector_manifests(directory: Path | None = None) -> list[ConnectorManifest]:
    base = directory or _MANIFEST_DIR
    result: list[ConnectorManifest] = []
    for path in sorted(base.glob("*")):
        if path.suffix.lower() not in {".json", ".yaml", ".yml"}:
            continue
        data = _read_manifest(path)
        result.append(
            ConnectorManifest(
                connector_id=str(_required(data, "connector_id", path)),
                display_name=str(_required(data, "display_name", path)),
                vendor=str(_required(data, "vendor", path)),
                runtime_type=cast(
                    RuntimeType,
                    _literal(data, "runtime_type", path, _RUNTIME_TYPES),
                ),
                transport=cast(TransportType, _literal(data, "transport", path, _TRANSPORT_TYPES)),
                adapter_key=str(_required(data, "adapter_key", path)),
                auth_modes=[cast(AuthMode, item) for item in _auth_modes(data, path)],
                capabilities=_capabilities(data, path),
                display=_optional_mapping(data, "display", path),
                defaults=_optional_mapping(data, "defaults", path),
                tool_overrides=_override_mapping(data, "tools", path),
                resource_overrides=_override_mapping(data, "resources", path),
                prompt_overrides=_override_mapping(data, "prompts", path),
            )
        )
    return result


def merge_capability_descriptor(
    *,
    connector_id: str,
    capability_type: CapabilityType,
    name: str,
    description: str,
    input_schema: dict[str, Any] | None = None,
    override: dict[str, Any] | None = None,
) -> CapabilityDescriptor:
    data = dict(override or {})
    risk_level = "read" if data.get("risk_level") == "read" else "high"
    canonical_name = (
        canonical_tool_name(connector_id, name)
        if capability_type == "tool"
        else f"{safe_mcp_name(connector_id, 'connector')}:{capability_type}:{safe_mcp_name(name)}"
    )
    return CapabilityDescriptor(
        type=capability_type,
        connector_id=connector_id,
        name=name,
        canonical_name=canonical_name,
        description=str(data.get("description") or description or ""),
        input_schema=dict(input_schema or {}),
        risk_level=cast(RiskLevel, risk_level),
        requires_confirmation=bool(data.get("requires_confirmation", risk_level != "read")),
        enabled_by_default=bool(data.get("enabled_by_default", False)),
        display=dict(data.get("display") or {}),
    )
