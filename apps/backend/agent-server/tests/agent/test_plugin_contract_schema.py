import json
from pathlib import Path

from scripts.export_plugin_runtime_openapi import build_openapi


def test_generated_contract_has_no_drift_and_uses_request_authority():
    path = Path("schema/plugin-runtime.openapi.json")
    assert json.loads(path.read_text(encoding="utf-8")) == build_openapi()
    schema = build_openapi()["components"]["schemas"]
    assert schema["ConnectorDescriptorV1"]["additionalProperties"] is False
    assert schema["ConnectorDescriptorV1"]["properties"]["bearerToken"]["writeOnly"] is True
    assert set(schema["RFEMDiagnosticV1"]["properties"]) == {"expectedGeneration", "expectedRevision", "kind"}
