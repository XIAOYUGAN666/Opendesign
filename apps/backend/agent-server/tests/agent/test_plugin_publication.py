from copy import deepcopy

import pytest
from app.agent.plugin_runtime.discovery import canonical_digest, normalize_tools
from app.agent.plugin_runtime.publication import derive_publication
from app.agent.plugin_runtime.types import InstalledPluginSubmissionV1
from mcp.types import Tool
from pydantic import ValidationError

from tests.agent.test_plugin_contract_schema import publication


def submit(tools):
    value = publication()
    value["tools"] = tools
    value["toolCatalogDigest"] = canonical_digest(
        {
            "normalizationVersion": 1,
            "tools": normalize_tools([Tool.model_validate(t) for t in tools]),
        }
    )
    return InstalledPluginSubmissionV1.model_validate(value)


def declaration(**extra):
    return {"name": "read_model", "inputSchema": {"type": "object"}, **extra}


def test_standard_signed_mcp_declaration_needs_no_caller_fingerprint():
    derived = derive_publication(submit([declaration()]))
    assert derived.tools[0].semanticFingerprint.startswith("sha256:")
    assert len(derived.tools[0].semanticFingerprint) == 71


@pytest.mark.parametrize("tool_count", [1, 1024])
def test_valid_maximum_submission_has_room_for_internal_derived_fingerprints(
    tool_count,
):
    tools = [
        declaration(name=f"read_model_{index}", description="")
        for index in range(tool_count)
    ]
    base = submit(tools)
    spare = base.body_limit - len(base.model_dump_json().encode("utf-8"))
    tools[0]["description"] = "x" * spare
    bounded = submit(tools)
    assert len(bounded.model_dump_json().encode("utf-8")) == bounded.body_limit
    derived = derive_publication(bounded)
    assert len(derived.tools[0].semanticFingerprint) == 71
    assert derived.tools[0].description == bounded.tools[0].description
    assert len(derived.tools) == tool_count


def test_external_submission_still_rejects_one_byte_above_request_limit():
    base = submit([declaration(description="")])
    spare = base.body_limit - len(base.model_dump_json().encode("utf-8"))
    with pytest.raises(ValidationError, match="controlBodyTooLarge"):
        submit([declaration(description="x" * (spare + 1))])


def test_untrusted_caller_fingerprint_cannot_define_permission_semantics():
    first = derive_publication(
        submit([declaration(semanticFingerprint="sha256:" + "a" * 64)])
    )
    second = derive_publication(
        submit([declaration(semanticFingerprint="sha256:" + "b" * 64)])
    )
    assert first.tools[0].semanticFingerprint == second.tools[0].semanticFingerprint


def test_display_translation_changes_full_digest_without_resetting_semantics():
    first = derive_publication(
        submit([declaration(title="Read model", description="Reads the model.")])
    )
    second = derive_publication(
        submit([declaration(title="读取模型", description="读取工程模型。")])
    )
    assert first.toolCatalogDigest != second.toolCatalogDigest
    assert first.tools[0].semanticFingerprint == second.tools[0].semanticFingerprint


def test_annotation_display_name_does_not_reset_permission_semantics():
    first = derive_publication(
        submit([declaration(annotations={"title": "Read model", "readOnlyHint": True})])
    )
    second = derive_publication(
        submit([declaration(annotations={"title": "读取模型", "readOnlyHint": True})])
    )
    assert first.toolCatalogDigest != second.toolCatalogDigest
    assert first.tools[0].semanticFingerprint == second.tools[0].semanticFingerprint


@pytest.mark.parametrize(
    "change",
    [
        {"inputSchema": {"type": "object", "properties": {"mode": {"type": "string"}}}},
        {"outputSchema": {"type": "object"}},
        {"annotations": {"readOnlyHint": True}},
        {"_meta": {"executionContractVersion": "2"}},
        {"name": "read_other_model"},
    ],
)
def test_contract_risk_or_execution_metadata_change_changes_fingerprint(change):
    base = declaration(semanticFingerprint="sha256:" + "a" * 64)
    altered = deepcopy(base)
    altered.update(change)
    first = derive_publication(submit([base]))
    second = derive_publication(submit([altered]))
    assert first.tools[0].semanticFingerprint != second.tools[0].semanticFingerprint


def test_catalog_tampering_is_rejected_before_permission_derivation():
    value = submit([declaration()]).model_dump()
    value["tools"][0]["name"] = "write_model"
    with pytest.raises(ValidationError):
        InstalledPluginSubmissionV1.model_validate(value)


def test_publication_wire_contract_requires_raw_submission_not_internal_fingerprint():
    from scripts.export_plugin_runtime_openapi import build_openapi

    document = build_openapi()
    request = document["paths"]["/plugin-runtime/installations/{package_id}"]["put"][
        "requestBody"
    ]
    assert request["content"]["application/json"]["schema"]["$ref"].endswith(
        "/InstalledPluginSubmissionV1"
    )
    assert "InstalledPluginPublicationV1" in document["components"]["schemas"]
    assert (
        "/plugin-runtime/connectors/{connector_id}/diagnostics/application-info"
        in document["paths"]
    )
