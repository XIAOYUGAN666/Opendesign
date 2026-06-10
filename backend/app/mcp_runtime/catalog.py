from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from typing import Any

from app.mcp_runtime.models import CapabilityDescriptor, ConnectorManifest, RiskLevel


def _bool_annotation(annotations: dict[str, Any], *keys: str) -> bool | None:
    for key in keys:
        if key not in annotations:
            continue
        value = annotations[key]
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "on"}
        return bool(value)
    return None


def _risk_from_descriptor(
    descriptor: CapabilityDescriptor,
    override: dict[str, Any],
) -> tuple[RiskLevel, bool]:
    override_risk = str(override.get("risk_level") or "").strip().lower()
    confirmation_override = (
        bool(override["requires_confirmation"])
        if "requires_confirmation" in override
        else None
    )
    if override_risk == "read":
        return "read", bool(confirmation_override)
    if override_risk == "high":
        return "high", True if confirmation_override is None else confirmation_override
    read_only = _bool_annotation(descriptor.annotations, "readOnlyHint", "read_only")
    destructive = _bool_annotation(descriptor.annotations, "destructiveHint", "destructive")
    if read_only is True and destructive is not True:
        return "read", bool(confirmation_override)
    return "high", True if confirmation_override is None else confirmation_override


def merge_discovered_capabilities(
    manifest: ConnectorManifest,
    discovered: list[CapabilityDescriptor],
) -> list[CapabilityDescriptor]:
    result: list[CapabilityDescriptor] = []
    for item in discovered:
        override = dict(manifest.policy)
        override.update(
            manifest.tools.get(item.name)
            or manifest.tools.get(item.canonical_name)
            or {}
        )
        risk_level, confirmation = _risk_from_descriptor(item, override)
        display = dict(item.display)
        display.update(dict(override.get("display") or {}))
        result.append(
            replace(
                item,
                risk_level=risk_level,
                requires_confirmation=confirmation,
                disabled_by_default=bool(
                    override.get("disabled_by_default", item.disabled_by_default)
                ),
                enabled_by_default=bool(
                    override.get("enabled_by_default", item.enabled_by_default)
                ),
                display=display,
            )
        )
    return result


def build_catalog_revision(
    manifest: ConnectorManifest,
    capabilities: list[CapabilityDescriptor],
) -> str:
    payload = {
        "connector_id": manifest.id,
        "profiles": {
            name: {
                "includes": profile.includes,
                "tools": profile.tools,
                "disabled_tools": profile.disabled_tools,
                "skill_injection": profile.skill_injection,
            }
            for name, profile in sorted(manifest.profiles.items())
        },
        "capabilities": [
            {
                "type": item.type,
                "name": item.name,
                "canonical_name": item.canonical_name,
                "risk_level": item.risk_level,
                "requires_confirmation": item.requires_confirmation,
                "disabled_by_default": item.disabled_by_default,
            }
            for item in sorted(capabilities, key=lambda value: value.canonical_name)
        ],
    }
    serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:16]
