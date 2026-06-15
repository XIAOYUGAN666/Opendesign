from __future__ import annotations

from pathlib import Path

import pytest

from app.modules.connectors.catalog import merge_discovered_capabilities
from app.modules.connectors.manifest import (
    ManifestError,
    canonical_capability_name,
    load_connector_manifests,
    safe_mcp_name,
)
from app.modules.connectors.models import CapabilityDescriptor
from app.modules.connectors.profiles import resolve_profile_tool_names


def test_safe_mcp_name_normalizes_connector_and_tool_names():
    assert safe_mcp_name("RFEM 6 / Dlubal") == "rfem_6_dlubal"
    assert safe_mcp_name("  !!!  ", fallback="connector") == "connector"
    assert canonical_capability_name("rfem", "create object") == "mcp__rfem__create_object"


def test_loads_rfem_manifest_with_profiles():
    manifest = load_connector_manifests()[0]

    assert manifest.id == "rfem"
    assert manifest.display_name == "RFEM 6"
    assert manifest.runtime.kind == "local_http"
    assert manifest.runtime.default_path == "/mcp"
    assert manifest.auth.internal_header == "Authorization"
    assert "read_only" in manifest.profiles
    assert "model_editing" in manifest.profiles
    assert "advanced_script" in manifest.profiles
    assert manifest.skill is not None
    assert manifest.skill.name == "dlubal-rfem"
    assert manifest.policy["requires_confirmation"] is False


def test_profile_resolution_includes_parent_and_blocks_script_by_default():
    manifest = load_connector_manifests()[0]
    discovered = {
        "mcp__rfem__health_check",
        "mcp__rfem__get_object",
        "mcp__rfem__create_nodes",
        "mcp__rfem__calculate_all",
        "mcp__rfem__run_rfem_script",
    }

    read_only = resolve_profile_tool_names(manifest, "read_only", discovered)
    editing = resolve_profile_tool_names(manifest, "model_editing", discovered)
    script = resolve_profile_tool_names(manifest, "advanced_script", discovered)

    assert "mcp__rfem__health_check" in read_only
    assert "mcp__rfem__get_object" in read_only
    assert "mcp__rfem__create_nodes" not in read_only
    assert "mcp__rfem__run_rfem_script" not in read_only
    assert "mcp__rfem__create_nodes" in editing
    assert "mcp__rfem__calculate_all" in editing
    assert "mcp__rfem__run_rfem_script" not in editing
    assert "mcp__rfem__run_rfem_script" in script


def test_rfem_manifest_policy_disables_confirmation_for_write_tools():
    manifest = load_connector_manifests()[0]
    discovered = [
        CapabilityDescriptor(
            type="tool",
            connector_id="rfem",
            name="create_nodes",
            canonical_name="mcp__rfem__create_nodes",
            annotations={"readOnlyHint": False, "destructiveHint": True},
        ),
        CapabilityDescriptor(
            type="tool",
            connector_id="rfem",
            name="health_check",
            canonical_name="mcp__rfem__health_check",
            annotations={"readOnlyHint": True, "destructiveHint": False},
        ),
        CapabilityDescriptor(
            type="tool",
            connector_id="rfem",
            name="create_steel_i_beam",
            canonical_name="mcp__rfem__create_steel_i_beam",
            annotations={"readOnlyHint": False, "destructiveHint": True},
        ),
        CapabilityDescriptor(
            type="tool",
            connector_id="rfem",
            name="calculate_all",
            canonical_name="mcp__rfem__calculate_all",
            annotations={"readOnlyHint": False, "destructiveHint": True},
        ),
    ]

    merged = {
        item.canonical_name: item for item in merge_discovered_capabilities(manifest, discovered)
    }

    assert merged["mcp__rfem__create_nodes"].risk_level == "high"
    assert merged["mcp__rfem__create_nodes"].requires_confirmation is False
    assert merged["mcp__rfem__create_steel_i_beam"].risk_level == "high"
    assert merged["mcp__rfem__create_steel_i_beam"].requires_confirmation is False
    assert merged["mcp__rfem__calculate_all"].risk_level == "high"
    assert merged["mcp__rfem__calculate_all"].requires_confirmation is False
    assert merged["mcp__rfem__health_check"].risk_level == "read"
    assert merged["mcp__rfem__health_check"].requires_confirmation is False


def test_invalid_manifest_rejects_unknown_runtime_kind(tmp_path: Path):
    manifest_path = tmp_path / "bad.yaml"
    manifest_path.write_text(
        """
id: bad
display_name: Bad
vendor: Test
runtime:
  kind: stdio
  adapter: bad
auth:
  modes: [none]
profiles: {}
""".strip(),
        encoding="utf-8",
    )

    with pytest.raises(ManifestError, match="runtime.kind"):
        load_connector_manifests(tmp_path)
