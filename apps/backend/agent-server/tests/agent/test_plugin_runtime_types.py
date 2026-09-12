import pytest
from pydantic import ValidationError

from app.agent.plugin_runtime.types import ConnectorDescriptorV1
from tests.agent.test_plugin_registry import snapshot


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
    ("providerBuildId", "sha256:" + "A" * 64), ("headers", {}),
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
