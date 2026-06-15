from __future__ import annotations

from app.modules.connectors.manifest import canonical_capability_name
from app.modules.connectors.models import ConnectorManifest


def _expand_tool_name(manifest: ConnectorManifest, name: str) -> str:
    text = str(name or "").strip()
    if text.startswith("mcp__"):
        return text
    return canonical_capability_name(manifest.id, text)


def resolve_profile_tool_names(
    manifest: ConnectorManifest,
    profile_name: str,
    discovered_tool_names: set[str],
) -> list[str]:
    resolved: list[str] = []
    seen_profiles: set[str] = set()

    def visit(name: str) -> None:
        if name in seen_profiles:
            return
        seen_profiles.add(name)
        profile = manifest.profiles.get(name)
        if profile is None:
            raise KeyError(f"Unknown profile for {manifest.id}: {name}")
        for parent in profile.includes:
            visit(parent)
        for raw_tool_name in profile.tools:
            canonical = _expand_tool_name(manifest, raw_tool_name)
            if canonical in discovered_tool_names and canonical not in resolved:
                resolved.append(canonical)
        for raw_tool_name in profile.disabled_tools:
            canonical = _expand_tool_name(manifest, raw_tool_name)
            if canonical in resolved:
                resolved.remove(canonical)

    visit(profile_name)
    return resolved
