"""Generate the plugin control contract from its Pydantic authority models."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.agent.plugin_runtime.types import (
    DiagnosticResponseV1,
    DrainResponseV1,
    ExpectedConnectorV1,
    HostRevisionV1,
    HostSnapshotV1,
    PluginToolsV1,
    PreferenceResponseV1,
    RegistryStatusV1,
    RFEMDiagnosticV1,
    ToolPreferencesUpdateV1,
)


def build_openapi() -> dict:
    contracts = [
        (
            "put",
            "/plugin-runtime/host-snapshot",
            HostSnapshotV1,
            RegistryStatusV1,
            "host",
        ),
        ("get", "/plugin-runtime/status", None, RegistryStatusV1, "host"),
        ("post", "/plugin-runtime/renew", HostRevisionV1, RegistryStatusV1, "host"),
        (
            "post",
            "/plugin-runtime/connectors/{connector_id}/drain",
            ExpectedConnectorV1,
            DrainResponseV1,
            "host",
        ),
        ("get", "/plugin-runtime/connectors", None, RegistryStatusV1, "ui"),
        (
            "get",
            "/plugin-runtime/connectors/{connector_id}/tools",
            None,
            PluginToolsV1,
            "ui",
        ),
        (
            "put",
            "/plugin-runtime/connectors/{connector_id}/tool-preferences",
            ToolPreferencesUpdateV1,
            PreferenceResponseV1,
            "ui",
        ),
        (
            "post",
            "/plugin-runtime/connectors/{connector_id}/diagnostics/mcp",
            ExpectedConnectorV1,
            DiagnosticResponseV1,
            "ui",
        ),
        (
            "post",
            "/plugin-runtime/connectors/{connector_id}/diagnostics/rfem",
            RFEMDiagnosticV1,
            DiagnosticResponseV1,
            "ui",
        ),
    ]
    schemas, paths = {}, {}
    for method, path, request, response, role in contracts:
        for model in (request, response):
            if model is None:
                continue
            schema = model.model_json_schema(
                ref_template="#/components/schemas/{model}", mode="validation"
            )
            for name, definition in schema.pop("$defs", {}).items():
                if name in schemas and schemas[name] != definition:
                    raise ValueError("conflictingContractDefinition")
                schemas[name] = definition
            schemas[model.__name__] = schema
        operation = {
            "security": [{role + "Bearer": []}],
            "responses": {
                "200": {
                    "description": "Successful response",
                    "content": {
                        "application/json": {
                            "schema": {
                                "$ref": "#/components/schemas/" + response.__name__
                            }
                        }
                    },
                },
            },
        }
        if "{connector_id}" in path:
            operation["parameters"] = [
                {
                    "name": "connector_id",
                    "in": "path",
                    "required": True,
                    "schema": {"type": "string", "pattern": "^ci_[0-9a-f]{32}$"},
                }
            ]
        if request is not None:
            operation["requestBody"] = {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": {"$ref": "#/components/schemas/" + request.__name__}
                    }
                },
            }
        paths.setdefault(path, {})[method] = operation
    return {
        "openapi": "3.1.0",
        "info": {"title": "Plugin Runtime", "version": "1.0.0"},
        "paths": paths,
        "components": {
            "schemas": schemas,
            "securitySchemes": {
                role + "Bearer": {"type": "http", "scheme": "bearer"}
                for role in ("ui", "host")
            },
        },
    }


if __name__ == "__main__":
    path = ROOT / "schema/plugin-runtime.openapi.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    rendered = (
        json.dumps(build_openapi(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )
    if sys.argv[1:] == ["--check"]:
        if not path.exists() or path.read_text(encoding="utf-8") != rendered:
            raise SystemExit("plugin runtime OpenAPI is out of date")
    elif sys.argv[1:]:
        raise SystemExit("usage: export_plugin_runtime_openapi.py [--check]")
    else:
        path.write_text(rendered, encoding="utf-8")
