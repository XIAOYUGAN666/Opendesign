from __future__ import annotations

from typing import Any


def _normalized_metadata(tool: Any) -> dict[str, Any]:
    metadata = getattr(tool, "metadata", None)
    return dict(metadata) if isinstance(metadata, dict) else {}


def _parse_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"1", "true", "yes", "on"}:
            return True
        if normalized in {"0", "false", "no", "off"}:
            return False
        return None
    if value is None:
        return None
    return bool(value)


def _metadata_bool(metadata: dict[str, Any], *keys: str) -> bool | None:
    for key in keys:
        if key in metadata:
            return _parse_bool(metadata[key])
    return None


def is_read_only_tool(tool: Any) -> bool:
    metadata = _normalized_metadata(tool)
    read_only = _metadata_bool(
        metadata,
        "read_only",
        "readOnlyHint",
        "readOnly",
        "readonly",
    )
    if read_only is not None:
        return read_only
    destructive = _metadata_bool(metadata, "destructiveHint", "destructive")
    if destructive is not None:
        return not destructive
    return str(metadata.get("risk_level") or "").strip().lower() == "read"


def is_high_risk_tool(tool: Any) -> bool:
    metadata = _normalized_metadata(tool)
    risk_level = str(metadata.get("risk_level") or "").strip().lower()
    if risk_level == "high":
        return True
    if risk_level == "read":
        return False
    read_only = _metadata_bool(
        metadata,
        "read_only",
        "readOnlyHint",
        "readOnly",
        "readonly",
    )
    if read_only is not None:
        return not read_only
    destructive = _metadata_bool(metadata, "destructiveHint", "destructive")
    if destructive is not None:
        return destructive
    return False
