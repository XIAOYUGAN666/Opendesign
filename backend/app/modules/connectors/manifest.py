from __future__ import annotations

import re
from pathlib import Path
from typing import Any, cast

import yaml

from app.modules.connectors.models import (
    AuthConfig,
    AuthMode,
    ConnectorManifest,
    ProfileConfig,
    RuntimeConfig,
    RuntimeKind,
    SkillConfig,
)

_MANIFEST_DIR = Path(__file__).resolve().parent / "manifests"
_SAFE_RE = re.compile(r"[^a-zA-Z0-9_-]+")
_RUNTIME_KINDS = {"local_http", "remote_http"}
_AUTH_MODES = {"none", "local_secret", "bearer", "oauth_reserved"}


class ManifestError(RuntimeError):
    pass


def safe_mcp_name(value: str, fallback: str = "item") -> str:
    normalized = _SAFE_RE.sub("_", str(value or "").strip()).strip("_").lower()
    return normalized or fallback


def canonical_capability_name(connector_id: str, name: str) -> str:
    return f"mcp__{safe_mcp_name(connector_id, 'connector')}__{safe_mcp_name(name, 'tool')}"


def _read_yaml(path: Path) -> dict[str, Any]:
    parsed = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(parsed, dict):
        raise ManifestError(f"{path.name} must contain a mapping")
    return parsed


def _required(data: dict[str, Any], key: str, path: Path) -> Any:
    value = data.get(key)
    if value in (None, ""):
        raise ManifestError(f"{path.name} missing required field: {key}")
    return value


def _string_list(raw: Any, *, field_name: str, path: Path) -> list[str]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ManifestError(f"{path.name} field {field_name} must be a list")
    return [str(item).strip() for item in raw if str(item).strip()]


def _runtime(data: dict[str, Any], path: Path) -> RuntimeConfig:
    raw = _required(data, "runtime", path)
    if not isinstance(raw, dict):
        raise ManifestError(f"{path.name} field runtime must be a mapping")
    kind = str(_required(raw, "kind", path)).strip()
    if kind not in _RUNTIME_KINDS:
        raise ManifestError(f"{path.name} runtime.kind must be local_http or remote_http")
    return RuntimeConfig(
        kind=cast(RuntimeKind, kind),
        adapter=str(_required(raw, "adapter", path)),
        default_host=str(raw.get("default_host") or "127.0.0.1"),
        default_port=int(raw.get("default_port") or 8000),
        default_path=str(raw.get("default_path") or "/mcp"),
        default_transport=str(raw.get("default_transport") or "streamable-http"),
        timeout_seconds=int(raw.get("timeout_seconds") or 1800),
        module=str(raw["module"]) if raw.get("module") else None,
        python=str(raw["python"]) if raw.get("python") else None,
        url=str(raw["url"]) if raw.get("url") else None,
    )


def _auth(data: dict[str, Any], path: Path) -> AuthConfig:
    raw = data.get("auth") or {"modes": ["none"]}
    if not isinstance(raw, dict):
        raise ManifestError(f"{path.name} field auth must be a mapping")
    modes = _string_list(raw.get("modes") or ["none"], field_name="auth.modes", path=path)
    for mode in modes:
        if mode not in _AUTH_MODES:
            raise ManifestError(f"{path.name} auth.modes contains unsupported value: {mode}")
    return AuthConfig(
        modes=[cast(AuthMode, mode) for mode in modes],
        internal_header=str(raw.get("internal_header") or "Authorization"),
        internal_scheme=str(raw.get("internal_scheme") or "Bearer"),
    )


def _profiles(data: dict[str, Any], path: Path) -> dict[str, ProfileConfig]:
    raw = data.get("profiles") or {}
    if not isinstance(raw, dict):
        raise ManifestError(f"{path.name} field profiles must be a mapping")
    profiles: dict[str, ProfileConfig] = {}
    for name, value in raw.items():
        if not isinstance(value, dict):
            raise ManifestError(f"{path.name} profile {name} must be a mapping")
        profiles[str(name)] = ProfileConfig(
            description=str(value.get("description") or ""),
            includes=_string_list(
                value.get("includes"),
                field_name=f"profiles.{name}.includes",
                path=path,
            ),
            tools=_string_list(value.get("tools"), field_name=f"profiles.{name}.tools", path=path),
            disabled_tools=_string_list(
                value.get("disabled_tools"),
                field_name=f"profiles.{name}.disabled_tools",
                path=path,
            ),
            skill_injection=str(value["skill_injection"]) if value.get("skill_injection") else None,
        )
    return profiles


def _optional_mapping(data: dict[str, Any], key: str, path: Path) -> dict[str, Any]:
    raw = data.get(key)
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ManifestError(f"{path.name} field {key} must be a mapping")
    return dict(raw)


def _skill(data: dict[str, Any], path: Path) -> SkillConfig | None:
    raw = data.get("skill")
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ManifestError(f"{path.name} field skill must be a mapping")
    injection = raw.get("injection") or {}
    if not isinstance(injection, dict):
        raise ManifestError(f"{path.name} field skill.injection must be a mapping")
    return SkillConfig(
        name=str(_required(raw, "name", path)),
        injection={str(key): str(value) for key, value in injection.items()},
    )


def load_connector_manifests(directory: str | Path | None = None) -> list[ConnectorManifest]:
    base = Path(directory) if directory is not None else _MANIFEST_DIR
    manifests: list[ConnectorManifest] = []
    for path in sorted(base.glob("*.yaml")):
        data = _read_yaml(path)
        manifests.append(
            ConnectorManifest(
                id=str(_required(data, "id", path)),
                display_name=str(_required(data, "display_name", path)),
                vendor=str(_required(data, "vendor", path)),
                runtime=_runtime(data, path),
                auth=_auth(data, path),
                profiles=_profiles(data, path),
                skill=_skill(data, path),
                policy=_optional_mapping(data, "policy", path),
                display=_optional_mapping(data, "display", path),
                tools=_optional_mapping(data, "tools", path),
                resources=_optional_mapping(data, "resources", path),
                prompts=_optional_mapping(data, "prompts", path),
            )
        )
    return manifests
