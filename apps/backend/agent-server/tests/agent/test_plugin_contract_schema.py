import json
from copy import deepcopy
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.agent.plugin_runtime import types
from scripts.export_plugin_runtime_openapi import build_openapi


def test_generated_contract_has_no_drift_and_uses_request_authority():
    path = Path("schema/plugin-runtime.openapi.json")
    assert json.loads(path.read_text(encoding="utf-8")) == build_openapi()
    schema = build_openapi()["components"]["schemas"]
    assert schema["ConnectorDescriptorV1"]["additionalProperties"] is False
    assert (
        schema["ConnectorDescriptorV1"]["properties"]["bearerToken"]["writeOnly"]
        is True
    )
    assert set(schema["RFEMDiagnosticV1"]["properties"]) == {
        "expectedGeneration",
        "expectedRevision",
        "kind",
    }


def test_get_and_put_preferences_share_authority_response():
    routes = build_openapi()["paths"]["/plugin-runtime/packages/{package_id}/tool-preferences"]
    assert "get" in routes
    assert routes["get"]["responses"] == routes["put"]["responses"]
    assert routes["get"]["security"] == [{"uiBearer": []}]


def contract(name):
    model = getattr(types, name, None)
    assert model is not None, f"missing authority model {name}"
    return model


def resource():
    return {
        "identity": {
            "sourceIdentity": "github:XIAOYUGAN666/opendesign-plugins",
            "packageId": "dlubal-rfem",
        },
        "pluginVersion": "0.1.0",
        "artifactVariantId": "windows-x86_64",
        "providerBuildId": "sha256:" + "a" * 64,
        "toolCatalogDigest": "sha256:268a1b783cf2de8245cc35adc7312435a251e478a4cf74d82c9d7dc9939f5442",
        "configurationRevision": 1,
        "resourceRevision": 1,
        "secretRevision": 1,
    }


def configuration():
    return {
        "schemaVersion": 1,
        "packageId": "dlubal-rfem",
        "revision": 1,
        "effectiveResourceRevision": resource()["resourceRevision"],
        "pendingApply": False,
        "configurationSchema": {
            "title": "Dlubal RFEM",
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "dlubal-api-key": {
                    "type": "string",
                    "writeOnly": True,
                    "format": "password",
                },
            },
            "required": ["dlubal-api-key"],
        },
        "ordinarySchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
        "values": {},
        "secretSlots": [
            {
                "fieldId": "dlubal-api-key",
                "componentId": "dlubal-rfem",
                "requiredForEngineering": True,
                "configured": True,
                "revision": 1,
                "status": "storedUnverified",
            }
        ],
    }


def publication():
    return {
        "schemaVersion": 1,
        **resource(),
        "configuration": configuration(),
        "tools": [
            {
                "name": "get_rfem_application_info",
                "inputSchema": {"type": "object"},
                "semanticFingerprint": "sha256:" + "c" * 64,
            }
        ],
    }


def descriptor():
    return {
        **resource(),
        "connectorInstanceId": "ci_" + "d" * 32,
        "generation": 1,
        "url": "http://127.0.0.1:45823/mcp",
        "bearerToken": "z" * 64,
        "softwareIdentity": "si_" + "e" * 32,
        "connectionState": "storedUnverified",
    }


def snapshot():
    return {
        "schemaVersion": 2,
        "hostGeneration": "00000000-0000-0000-0000-000000000001",
        "revision": 1,
        "leaseTtlSeconds": 30,
        "connectors": [descriptor()],
        "installations": [{"resource": resource(), "enabled": True, "generation": 1}],
        "executionObservations": [{"resource": resource(), "generation": 1, "sequence": 1, "state": "idle", "ageMilliseconds": 0}],
    }


def test_unprepared_publication_is_zero_revision_but_not_callable():
    payload = publication()
    payload.update(configurationRevision=0, resourceRevision=0, secretRevision=0)
    payload["configuration"].update(revision=0, effectiveResourceRevision=0)
    assert types.InstalledPluginPublicationV1.model_validate(payload).resourceRevision == 0
    value = descriptor()
    value.update(configurationRevision=0, resourceRevision=0)
    with pytest.raises(ValidationError):
        types.ConnectorDescriptorV2.model_validate(value)


def test_zero_metadata_can_leave_required_ordinary_values_unprepared():
    payload = publication()
    payload.update(configurationRevision=0, resourceRevision=0, secretRevision=0)
    payload["configuration"].update(revision=0, effectiveResourceRevision=0)
    payload["configuration"]["ordinarySchema"] = {"type": "object", "additionalProperties": False, "properties": {"mode": {"type": "string"}}, "required": ["mode"]}
    assert types.InstalledPluginPublicationV1.model_validate(payload).configuration.values == {}
    payload["configuration"]["values"] = {"unknown": "unsafe"}
    with pytest.raises(ValidationError):
        types.InstalledPluginPublicationV1.model_validate(payload)
    payload["configuration"].update(values={}, revision=1, effectiveResourceRevision=1)
    payload.update(configurationRevision=1, resourceRevision=1)
    with pytest.raises(ValidationError):
        types.InstalledPluginPublicationV1.model_validate(payload)


def test_generated_controls_preserve_owner():
    schemas = build_openapi()["components"]["schemas"]
    required = {
        "InstalledPluginPublicationV1",
        "HostSnapshotV2",
        "ConnectorDescriptorV2",
        "PluginIdentityV2",
        "PluginToolsV2",
        "ToolPreferenceV2",
        "ToolPreferencesUpdateV2",
        "PreferenceResponseV2",
        "RFEMDiagnosticV2",
        "DiagnosticResponseV2",
        "MaintenanceRequestV1",
        "MaintenanceCompletionV1",
        "MaintenanceDecisionV1",
        "EndTaskRequestV1",
        "EndTaskResultV1",
    }
    assert required <= schemas.keys()
    for name in required:
        assert schemas[name]["additionalProperties"] is False
    assert (
        schemas["PluginIdentityV2"]["properties"]["sourceIdentity"]["const"]
        == "github:XIAOYUGAN666/opendesign-plugins"
    )


def test_v2_raw_name_schema_follows_mcp_while_v1_keeps_legacy_name():
    schemas = build_openapi()["components"]["schemas"]
    raw = schemas["ToolPreferenceV2"]["properties"]["nativeToolName"]
    assert raw["type"] == "string"
    assert "pattern" not in raw and "maxLength" not in raw
    legacy = schemas["ToolPreferenceV1"]["properties"]["nativeToolName"]
    assert legacy["pattern"] == "^[A-Za-z0-9_.-]{1,128}$"


def test_publication_over_limit_fails_closed():
    raw = publication()
    for tool in raw["tools"]:
        tool.pop("semanticFingerprint")
    for name, declaration in [("InstalledPluginSubmissionV1", raw), ("InstalledPluginPublicationV1", publication())]:
        model = contract(name)
        boundary = 4 * 1024 * 1024 if name == "InstalledPluginSubmissionV1" else model.body_limit
        payload = json.dumps(declaration).encode()
        model.model_validate_json(payload + b" " * (boundary - len(payload)))
        with pytest.raises(ValueError):
            model.model_validate_json(payload + b" " * (boundary + 1 - len(payload)))
    compact = contract("HostSnapshotV2")
    payload = json.dumps(snapshot()).encode()
    compact.model_validate_json(payload + b" " * (64 * 1024 - len(payload)))
    with pytest.raises(ValueError):
        compact.model_validate_json(payload + b" " * (64 * 1024 + 1 - len(payload)))


def test_configuration_snapshot_contains_no_secret():
    model = contract("InstalledPluginPublicationV1")
    value = model.model_validate(publication())
    assert value.configuration.values == {}
    for field in ("values", "configurationSchema", "ordinarySchema"):
        invalid = deepcopy(publication())
        invalid["configuration"][field]["dlubal-api-key"] = "PRIVATE-MARKER"
        with pytest.raises(ValidationError) as error:
            model.model_validate(invalid)
        assert "PRIVATE-MARKER" not in str(error.value)


def test_required_secret_status_is_generated_without_plaintext():
    value = contract("InstalledPluginPublicationV1").model_validate(publication())
    slot = value.configuration.secretSlots[0]
    assert slot.fieldId == "dlubal-api-key" and slot.requiredForEngineering
    assert "secretValue" not in value.model_dump_json()
    invalid = deepcopy(publication())
    invalid["configuration"]["secretSlots"][0]["value"] = "PRIVATE-MARKER"
    with pytest.raises(ValidationError):
        contract("InstalledPluginPublicationV1").model_validate(invalid)


def test_saved_secret_does_not_imply_engineering_ready():
    value = contract("ConnectorDescriptorV2").model_validate(descriptor())
    assert value.connectionState == "storedUnverified"
    assert "z" * 64 not in repr(value)
    assert "bearerToken" not in value.model_dump()
    helper = getattr(types, "to_private_host_snapshot_payload", None)
    assert callable(helper), "missing private transport serializer"
    safe = contract("HostSnapshotV2").model_validate(snapshot())
    assert "z" * 64 not in safe.model_dump_json()
    assert helper(safe)["connectors"][0]["bearerToken"] == "z" * 64


@pytest.mark.parametrize(
    "field,value",
    [
        (
            "identity",
            {"sourceIdentity": "github:attacker/repo", "packageId": "dlubal-rfem"},
        ),
        ("configurationRevision", 2),
        ("authority", "host"),
    ],
)
def test_publication_rejects_mismatched_identity_and_authority(field, value):
    invalid = publication()
    invalid[field] = value
    with pytest.raises(ValidationError):
        contract("InstalledPluginPublicationV1").model_validate(invalid)


def test_snapshot_rejects_duplicate_and_unsafe_endpoints():
    model = contract("HostSnapshotV2")
    invalid = snapshot()
    invalid["connectors"].append(descriptor())
    with pytest.raises(ValidationError):
        model.model_validate(invalid)
    for url in (
        "https://127.0.0.1:45823/mcp",
        "http://localhost:45823/mcp",
        "http://127.0.0.1:45823/mcp?key=unsafe",
        "http://user@127.0.0.1:45823/mcp",
    ):
        invalid = snapshot()
        invalid["connectors"][0]["url"] = url
        with pytest.raises(ValidationError):
            model.model_validate(invalid)


def test_diagnostic_is_bounded_readonly_revisioned_intent():
    model = contract("RFEMDiagnosticV2")
    request = {
        "operationId": "00000000-0000-0000-0000-000000000002",
        "expectedGeneration": 1,
        "expectedRevision": 1,
        "expectedSecretRevision": 1,
        "expectedResourceRevision": 1,
        "kind": "applicationInfo",
    }
    assert model.model_validate(request).kind == "applicationInfo"
    for changes in (
        {"kind": "health"},
        {"rawCommand": "write"},
        {"expectedSecretRevision": 0},
    ):
        with pytest.raises(ValidationError):
            model.model_validate({**request, **changes})


def test_tool_preferences_require_semantic_identity_and_three_permissions():
    model = contract("ToolPreferenceV2")
    value = {
        "nativeToolName": "write_rfem_model",
        "permission": "ask",
        "semanticFingerprint": "sha256:" + "a" * 64,
    }
    for permission in ("disabled", "ask", "allow"):
        assert (
            model.model_validate({**value, "permission": permission}).permission
            == permission
        )
    for changes in (
        {"permission": "always_allow"},
        {"enabled": True},
        {"semanticFingerprint": "bad"},
    ):
        with pytest.raises(ValidationError):
            model.model_validate({**value, **changes})


def test_end_intent_cannot_submit_graph_commands():
    model = contract("EndTaskRequestV1")
    request = {
        "threadId": "00000000-0000-0000-0000-000000000003",
        "checkpointId": "checkpoint",
        "interruptIds": ["interrupt"],
        "requestId": "00000000-0000-0000-0000-000000000004",
    }
    model.model_validate(request)
    for name in ("messages", "goto", "as_node", "authority"):
        with pytest.raises(ValidationError):
            model.model_validate({**request, name: "unsafe"})


def test_control_consumer_matches_python_schema():
    from scripts.export_plugin_runtime_openapi import build_schema_bundle

    bundle = build_schema_bundle()
    assert (
        json.loads(
            Path("schema/plugin-runtime.schema.json").read_text(encoding="utf-8")
        )
        == bundle
    )
    copied = Path(
        "../../desktop/src-tauri/resources/plugins/schemas/agent-control.schema.json"
    )
    assert copied.read_bytes() == Path("schema/plugin-runtime.schema.json").read_bytes()
    host_bytes = Path(
        "../../desktop/src-tauri/resources/plugins/schemas/plugin-configuration.schema.json"
    ).read_bytes()
    import hashlib

    assert hashlib.sha256(host_bytes).hexdigest() in Path(
        "app/agent/plugin_runtime/host_contract_generated.py"
    ).read_text(encoding="utf-8")
    from jsonschema_rs import validator_for

    original = build_openapi()["components"]["schemas"]["RFEMDiagnosticV2"][
        "properties"
    ]["kind"]
    derived = bundle["$defs"]["RFEMDiagnosticV2"]["properties"]["kind"]
    assert original["const"] == "applicationInfo"
    assert derived["enum"] == ["applicationInfo"] and "const" not in derived
    for value in ("applicationInfo", "health", 1, None, True, {}, []):
        assert validator_for(original).is_valid(value) == validator_for(
            derived
        ).is_valid(value)


def test_new_host_snapshot_and_diagnostic_routes_have_host_authority():
    paths = build_openapi()["paths"]
    snapshot_route = paths["/plugin-runtime/host-snapshot"]["put"]
    assert snapshot_route["requestBody"]["content"]["application/json"]["schema"][
        "$ref"
    ].endswith("/HostSnapshotV2")
    diagnostic = paths["/plugin-runtime/connectors/{connector_id}/diagnostics/application-info"][
        "post"
    ]
    assert diagnostic["security"] == [{"hostBearer": []}]
    assert diagnostic["requestBody"]["content"]["application/json"]["schema"][
        "$ref"
    ].endswith("/RFEMDiagnosticV2")


def test_publication_rejects_preview_digest_drift():
    invalid = publication()
    invalid["tools"][0]["inputSchema"] = {
        "type": "object",
        "properties": {"command": {"type": "string"}},
    }
    with pytest.raises(ValidationError):
        contract("InstalledPluginPublicationV1").model_validate(invalid)


def test_control_versions_reject_boolean_and_wrong_literal():
    for name, value in (
        ("InstalledPluginPublicationV1", publication()),
        ("HostSnapshotV2", snapshot()),
    ):
        model = contract(name)
        for version in (True, False, "1", 3):
            invalid = deepcopy(value)
            invalid["schemaVersion"] = version
            with pytest.raises(ValidationError):
                model.model_validate(invalid)


def test_configuration_uses_owner_projection_and_denies_external_retrieval():
    model = contract("InstalledPluginPublicationV1")
    valid = publication()
    valid["configuration"]["ordinarySchema"]["properties"] = {
        "units": {"type": "string", "enum": ["mm", "m"]}
    }
    valid["configuration"]["values"] = {"units": "mm"}
    assert model.model_validate(valid).configuration.values == {"units": "mm"}
    invalid = deepcopy(valid)
    invalid["configuration"]["values"]["units"] = "unsafe"
    with pytest.raises(ValidationError):
        model.model_validate(invalid)
    invalid = deepcopy(valid)
    invalid["configuration"]["ordinarySchema"]["properties"]["units"] = {
        "$ref": "https://example.invalid/forbidden"
    }
    with pytest.raises(ValidationError):
        model.model_validate(invalid)


def test_snapshot_ordinary_values_require_matching_validated_publication():
    model = contract("HostSnapshotV2")
    declaration = publication()
    declaration["configuration"]["ordinarySchema"]["properties"] = {
        "units": {"type": "string", "enum": ["mm", "m"]}
    }
    declaration["configuration"]["values"] = {"units": "mm"}
    registered = contract("InstalledPluginPublicationV1").model_validate(declaration)
    value = snapshot()
    value["connectors"][0]["ordinaryConfiguration"] = {"units": "mm"}
    with pytest.raises(ValidationError):
        model.model_validate(value)
    context = {"publications": {"dlubal-rfem": registered}}
    assert model.model_validate(value, context=context).connectors[
        0
    ].ordinaryConfiguration == {"units": "mm"}
    for ordinary in ({"units": "m"}, {}):
        invalid = deepcopy(value)
        invalid["connectors"][0]["ordinaryConfiguration"] = ordinary
        with pytest.raises(ValidationError):
            model.model_validate(invalid, context=context)
    for changes in (
        {"ordinaryConfiguration": {"dlubal-api-key": "PRIVATE-MARKER"}},
        {"providerBuildId": "sha256:" + "e" * 64},
        {"resourceRevision": 2},
    ):
        invalid = deepcopy(value)
        invalid["connectors"][0].update(changes)
        with pytest.raises(ValidationError) as error:
            model.model_validate(invalid, context=context)
        assert "PRIVATE-MARKER" not in str(error.value)


def test_snapshot_limit_counts_actual_utf8_private_payload_bytes():
    declaration = publication()
    declaration["configuration"]["ordinarySchema"]["properties"] = {
        "label": {"type": "string"}
    }
    declaration["configuration"]["values"] = {"label": "汉" * 11000}
    registered = contract("InstalledPluginPublicationV1").model_validate(declaration)
    value = snapshot()
    value["connectors"][0]["ordinaryConfiguration"] = declaration["configuration"][
        "values"
    ]
    assert (
        len(
            json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        )
        < 64 * 1024
    )
    contract("HostSnapshotV2").model_validate(
        value, context={"publications": {"dlubal-rfem": registered}}
    )
    declaration["configuration"]["values"] = {"label": "汉" * 22000}
    registered = contract("InstalledPluginPublicationV1").model_validate(declaration)
    value["connectors"][0]["ordinaryConfiguration"] = declaration["configuration"][
        "values"
    ]
    with pytest.raises(ValidationError):
        contract("HostSnapshotV2").model_validate(
            value, context={"publications": {"dlubal-rfem": registered}}
        )


def test_schema_adapter_preserves_literal_data_metadata():
    from scripts import export_plugin_runtime_openapi as exporter

    adapter = getattr(exporter, "adapt_consumer_schema", None)
    assert callable(adapter), "missing mechanical consumer adapter"
    data = {"title": "user-defined title", "const": "user-defined const"}
    schema = {
        "title": "OwnerModel",
        "type": "object",
        "properties": {
            "value": {
                "title": "Value",
                "type": "object",
                "default": data,
                "examples": [data],
            }
        },
    }
    result = adapter(schema)
    assert (
        result["title"] == "OwnerModel" and "title" not in result["properties"]["value"]
    )
    assert result["properties"]["value"]["default"] == data
    assert result["properties"]["value"]["examples"] == [data]


def test_generated_host_connection_state_propagates_to_agent(tmp_path, monkeypatch):
    import importlib.util
    import sys
    from typing import Literal, get_origin
    from scripts import export_plugin_runtime_openapi as exporter

    schema = json.loads(exporter.HOST_SCHEMA.read_text(encoding="utf-8"))
    schema["$defs"]["PluginConnectionStateV1"]["enum"].append("syntheticHostState")
    schema_path = tmp_path / "host.schema.json"
    schema_path.write_text(json.dumps(schema), encoding="utf-8")
    output = tmp_path / "app/agent/plugin_runtime/host_contract_generated.py"
    output.parent.mkdir(parents=True)
    monkeypatch.setattr(exporter, "HOST_SCHEMA", schema_path)
    monkeypatch.setattr(exporter, "ROOT", tmp_path)
    exporter.generate_host_consumer()

    def load(name, path):
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, name, module)
        spec.loader.exec_module(module)
        return module

    generated = load("_t05_synthetic_host", output)
    annotation = generated.SecretSlotStatusV1.model_fields["status"].annotation
    assert get_origin(annotation) is Literal
    # Replace only the generated contract input; load the actual authority source
    # in an isolated namespace, without changing live schema/files or globals.
    monkeypatch.setitem(
        sys.modules, "app.agent.plugin_runtime.host_contract_generated", generated
    )
    authority = load("_t05_synthetic_authority", Path(types.__file__))
    value = descriptor()
    value["connectionState"] = "syntheticHostState"
    assert (
        authority.ConnectorDescriptorV2.model_validate(value).connectionState
        == "syntheticHostState"
    )


def test_generated_host_revision_bounds_are_owned_by_host_schema():
    from app.agent.plugin_runtime.host_contract_generated import PluginConfigurationV1

    for path in ("revision", "slot"):
        invalid = configuration()
        if path == "revision":
            invalid["revision"] = 9007199254740992
        else:
            invalid["secretSlots"][0]["revision"] = 9007199254740992
        with pytest.raises(ValidationError):
            PluginConfigurationV1.model_validate(invalid)
