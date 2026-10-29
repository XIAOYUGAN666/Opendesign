import pytest
from pydantic import ValidationError

from app.agent.plugin_runtime.types import ConnectorDescriptorV1
from tests.agent.test_plugin_registry import snapshot


@pytest.mark.parametrize("native", ["读取模型", "model.inspect!", "x" * 180])
def test_v2_raw_name_uses_official_mcp_contract_and_v1_retains_legacy_validation(native):
    from mcp.types import Tool
    from app.agent.plugin_runtime.types import ToolPreferenceV1, ToolPreferenceV2
    declared = Tool(name=native, inputSchema={"type": "object"})
    choice = ToolPreferenceV2(nativeToolName=declared.name, permission="ask", semanticFingerprint="sha256:" + "a" * 64)
    assert ToolPreferenceV2.model_validate_json(choice.model_dump_json()).nativeToolName == declared.name
    with pytest.raises(ValidationError):
        ToolPreferenceV1(nativeToolName=native, enabled=True, approval="ask")


@pytest.mark.parametrize("url", [
    "http://localhost:8765/mcp", "https://127.0.0.1:8765/mcp",
    "http://127.0.0.1:8765/mcp/", "http://127.0.0.1:8765/mcp?",
    "http://127.0.0.1:8765/mcp#", "http://user@127.0.0.1:8765/mcp",
    "http://127.0.0.1:08765/mcp", "http://127.0.0.1:80/mcp",
    "http://127.0.0.1:65536/mcp", " http://127.0.0.1:8765/mcp",
])
def test_descriptor_rejects_noncanonical_endpoints(url):
    value = snapshot().connectors[0].model_dump()
    value["bearerToken"] = "valid_" + "a" * 40
    value["url"] = url
    with pytest.raises(ValidationError):
        ConnectorDescriptorV1.model_validate(value)


@pytest.mark.parametrize("field,value", [
    ("generation", True), ("generation", "1"), ("generation", 0),
    ("connectorInstanceId", "legacy"), ("pluginVersion", "latest"),
    ("connectorBuildId", "sha256:" + "A" * 64), ("headers", {}),
    ("bearerToken", "short"), ("bearerToken", "x" * 32 + "\n"),
])
def test_descriptor_rejects_invalid_or_extra_fields(field, value):
    payload = snapshot().connectors[0].model_dump()
    payload["bearerToken"] = "valid_" + "a" * 40
    payload[field] = value
    with pytest.raises(ValidationError):
        ConnectorDescriptorV1.model_validate(payload)


def test_secret_never_serializes_or_formats():
    descriptor = snapshot().connectors[0]
    token = descriptor.bearerToken.get_secret_value()
    assert token not in repr(descriptor)
    assert "bearerToken" not in descriptor.model_dump()
    assert token not in descriptor.model_dump_json()


def full_secret_publication():
    from tests.agent.test_plugin_contract_schema import publication

    value = publication()
    value["configuration"]["configurationSchema"] = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "dlubal-api-key": {
                "type": "string",
                "writeOnly": True,
                "format": "password",
            }
        },
        "required": ["dlubal-api-key"],
    }
    return value


def test_required_secret_schema_metadata_is_not_secret_value():
    from app.agent.plugin_runtime.types import InstalledPluginPublicationV1

    try:
        value = InstalledPluginPublicationV1.model_validate(full_secret_publication())
    except ValidationError:
        pytest.fail(
            "required secret schema metadata must be accepted without a key value"
        )
    assert value.configuration.configurationSchema["required"] == ["dlubal-api-key"]
    assert value.configuration.values == {}


@pytest.mark.parametrize("keyword", ["default", "example", "examples", "const", "enum"])
def test_secret_schema_values_remain_rejected(keyword):
    from app.agent.plugin_runtime.types import InstalledPluginPublicationV1

    value = full_secret_publication()
    node = value["configuration"]["configurationSchema"]["properties"]["dlubal-api-key"]
    node[keyword] = (
        ["PRIVATE-MARKER"] if keyword in {"examples", "enum"} else "PRIVATE-MARKER"
    )
    with pytest.raises(ValidationError):
        InstalledPluginPublicationV1.model_validate(value)


@pytest.mark.parametrize("slot_mode", ["missing", "mismatch"])
@pytest.mark.parametrize("keyword", ["default", "examples"])
def test_secret_marker_requires_matching_slot_even_with_unsafe_defaults(
    slot_mode, keyword
):
    from app.agent.plugin_runtime.types import InstalledPluginPublicationV1

    value = full_secret_publication()
    if slot_mode == "missing":
        value["configuration"]["secretSlots"] = []
    else:
        value["configuration"]["secretSlots"][0]["fieldId"] = "other-secret"
    node = value["configuration"]["configurationSchema"]["properties"]["dlubal-api-key"]
    node[keyword] = ["PRIVATE-MARKER"] if keyword == "examples" else "PRIVATE-MARKER"
    with pytest.raises(ValidationError) as error:
        InstalledPluginPublicationV1.model_validate(value)
    assert "PRIVATE-MARKER" not in str(error.value)


@pytest.mark.parametrize(
    "slot_mode", ["missing", "mismatch", "missing-property", "missing-markers"]
)
def test_secret_schema_slot_coverage_is_complete(slot_mode):
    from app.agent.plugin_runtime.types import InstalledPluginPublicationV1

    value = full_secret_publication()
    if slot_mode == "missing":
        value["configuration"]["secretSlots"] = []
    elif slot_mode == "mismatch":
        value["configuration"]["secretSlots"][0]["fieldId"] = "other-secret"
    elif slot_mode == "missing-property":
        value["configuration"]["configurationSchema"]["properties"] = {}
    else:
        node = value["configuration"]["configurationSchema"]["properties"][
            "dlubal-api-key"
        ]
        del node["writeOnly"]
        del node["format"]
    with pytest.raises(ValidationError):
        InstalledPluginPublicationV1.model_validate(value)
