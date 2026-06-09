from __future__ import annotations

from pathlib import Path

import pytest

from app.mcp_extensions.manifest import (
    ManifestError,
    load_connector_manifests,
    merge_capability_descriptor,
)


def test_load_connector_manifests_reads_mock_and_rfem_defaults():
    manifests = {item.connector_id: item for item in load_connector_manifests()}

    assert set(manifests) >= {"mock", "rfem"}
    assert manifests["mock"].runtime_type == "local"
    assert manifests["mock"].capabilities.tools is True
    assert manifests["mock"].capabilities.resources is True
    assert manifests["mock"].capabilities.prompts is True
    assert manifests["mock"].auth_modes == ["none"]
    assert manifests["rfem"].runtime_type == "local"
    assert "local_secret" in manifests["rfem"].auth_modes


def test_manifest_loader_rejects_missing_required_fields(tmp_path: Path):
    bad_manifest = tmp_path / "bad.yaml"
    bad_manifest.write_text("connector_id: bad\n", encoding="utf-8")

    with pytest.raises(ManifestError, match="display_name"):
        load_connector_manifests(tmp_path)


def test_manifest_loader_rejects_invalid_literal_fields(tmp_path: Path):
    bad_manifest = tmp_path / "bad.yaml"
    bad_manifest.write_text(
        "\n".join(
            [
                "connector_id: bad",
                "display_name: Bad MCP",
                "vendor: Test",
                "runtime_type: desktop",
                "transport: http",
                "adapter_key: bad",
                "auth_modes:",
                "  - none",
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(ManifestError, match="runtime_type"):
        load_connector_manifests(tmp_path)


def test_manifest_loader_rejects_invalid_auth_mode(tmp_path: Path):
    bad_manifest = tmp_path / "bad.yaml"
    bad_manifest.write_text(
        "\n".join(
            [
                "connector_id: bad",
                "display_name: Bad MCP",
                "vendor: Test",
                "runtime_type: local",
                "transport: http",
                "adapter_key: bad",
                "auth_modes:",
                "  - root_password",
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(ManifestError, match="auth_modes"):
        load_connector_manifests(tmp_path)


def test_manifest_loader_rejects_invalid_mapping_fields(tmp_path: Path):
    bad_manifest = tmp_path / "bad.yaml"
    bad_manifest.write_text(
        "\n".join(
            [
                "connector_id: bad",
                "display_name: Bad MCP",
                "vendor: Test",
                "runtime_type: local",
                "transport: http",
                "adapter_key: bad",
                "auth_modes:",
                "  - none",
                "display:",
                "  - invalid",
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(ManifestError, match="display"):
        load_connector_manifests(tmp_path)


def test_manifest_loader_rejects_non_object_overrides(tmp_path: Path):
    bad_manifest = tmp_path / "bad.yaml"
    bad_manifest.write_text(
        "\n".join(
            [
                "connector_id: bad",
                "display_name: Bad MCP",
                "vendor: Test",
                "runtime_type: local",
                "transport: http",
                "adapter_key: bad",
                "auth_modes:",
                "  - none",
                "tools:",
                "  search_catalog: invalid",
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(ManifestError, match="tools.search_catalog"):
        load_connector_manifests(tmp_path)


def test_merge_capability_descriptor_uses_mcp_schema_and_manifest_override():
    merged = merge_capability_descriptor(
        connector_id="mock",
        capability_type="tool",
        name="create_design_item",
        description="MCP description",
        input_schema={"type": "object", "properties": {"name": {"type": "string"}}},
        override={
            "risk_level": "high",
            "requires_confirmation": True,
            "enabled_by_default": False,
            "display": {
                "title": "创建设计对象",
                "renderer_key": "mock.create_design_item",
                "summary_fields": ["name"],
            },
        },
    )

    assert merged.connector_id == "mock"
    assert merged.canonical_name == "mcp__mock__create_design_item"
    assert merged.input_schema == {
        "type": "object",
        "properties": {"name": {"type": "string"}},
    }
    assert merged.risk_level == "high"
    assert merged.requires_confirmation is True
    assert merged.enabled_by_default is False
    assert merged.display["title"] == "创建设计对象"


def test_merge_capability_descriptor_defaults_read_tools_to_no_confirmation():
    merged = merge_capability_descriptor(
        connector_id="mock",
        capability_type="tool",
        name="search_catalog",
        description="Read-only search",
        input_schema={"type": "object"},
        override={"risk_level": "read"},
    )

    assert merged.risk_level == "read"
    assert merged.requires_confirmation is False
    assert merged.enabled_by_default is False


def test_merge_capability_descriptor_defaults_unknown_tool_to_high_risk_disabled():
    merged = merge_capability_descriptor(
        connector_id="mock",
        capability_type="tool",
        name="unconfigured_write",
        description="Unknown write tool",
        input_schema={"type": "object"},
        override=None,
    )

    assert merged.risk_level == "high"
    assert merged.requires_confirmation is True
    assert merged.enabled_by_default is False
