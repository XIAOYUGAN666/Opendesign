"""Generate the plugin control contract from its Pydantic authority models."""

from __future__ import annotations

import json
import hashlib
import re
import subprocess
from copy import deepcopy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

REPOSITORY = ROOT.parents[2]
HOST_SCHEMA = (
    REPOSITORY
    / "apps/desktop/src-tauri/resources/plugins/schemas/plugin-configuration.schema.json"
)


def generate_host_consumer(check=False):
    digest = hashlib.sha256(HOST_SCHEMA.read_bytes()).hexdigest()
    command = [
        sys.executable,
        "-m",
        "datamodel_code_generator",
        "--input",
        str(HOST_SCHEMA),
        "--input-file-type",
        "jsonschema",
        "--output-model-type",
        "pydantic_v2.BaseModel",
        "--output",
        str(ROOT / "app/agent/plugin_runtime/host_contract_generated.py"),
        "--target-python-version",
        "3.12",
        "--field-constraints",
        "--enum-field-as-literal",
        "all",
        "--extra-fields",
        "forbid",
        "--disable-timestamp",
        "--no-allow-remote-refs",
        "--formatters",
        "builtin",
        "--strict-types",
        "str",
        "int",
        "bool",
        "--use-default",
        "--strict-nullable",
        "--collapse-root-models",
        "--custom-file-header",
        f"# Generated from Host plugin-configuration.schema.json; do not edit.\n# Host SHA256: {digest}",
    ]
    if check:
        command.append("--check")
    subprocess.run(command, cwd=ROOT, check=True)


if __name__ == "__main__":
    if sys.argv[1:] and sys.argv[1:] != ["--check"]:
        raise SystemExit("usage: export_plugin_runtime_openapi.py [--check]")
    # Generate/check the upstream consumer before importing its models. A changed
    # Host schema must not leave cached old Python fields in this export process.
    generate_host_consumer(sys.argv[1:] == ["--check"])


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
from app.agent.plugin_runtime import types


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
    # Additive definitions preserve the active V1 consumers. New handlers are
    # declarations until their owning tasks implement authentication and routes.
    contracts.extend(
        [
            (
                "put",
                "/plugin-runtime/host-snapshot",
                types.HostSnapshotV2,
                types.RegistryStatusV1,
                "host",
            ),
            (
                "post",
                "/plugin-runtime/host-snapshot",
                types.HostSnapshotV2,
                types.RegistryStatusV1,
                "host",
            ),
            (
                "post",
                "/plugin-runtime/connectors/{connector_id}/diagnostics/application-info",
                types.RFEMDiagnosticV2,
                types.DiagnosticResponseV2,
                "host",
            ),
            (
                "put",
                "/plugin-runtime/installations/{package_id}",
                types.InstalledPluginSubmissionV1,
                types.RegistryStatusV1,
                "host",
            ),
            (
                "post",
                "/plugin-runtime/packages/{package_id}/maintenance",
                types.MaintenanceRequestV1,
                types.MaintenanceDecisionV1,
                "host",
            ),
            (
                "put",
                "/plugin-runtime/packages/{package_id}/maintenance",
                types.MaintenanceCompletionV1,
                types.MaintenanceDecisionV1,
                "host",
            ),
            (
                "get",
                "/plugin-runtime/packages/{package_id}/tools",
                None,
                types.PluginToolsV2,
                "ui",
            ),
            (
                "get",
                "/plugin-runtime/packages/{package_id}/tool-preferences",
                None,
                types.PreferenceResponseV2,
                "ui",
            ),
            (
                "put",
                "/plugin-runtime/packages/{package_id}/tool-preferences",
                types.ToolPreferencesUpdateV2,
                types.PreferenceResponseV2,
                "ui",
            ),
            (
                "post",
                "/plugin-runtime/threads/{thread_id}/end",
                types.EndTaskRequestV1,
                types.EndTaskResultV1,
                "ui",
            ),
            (
                "get",
                "/plugin-runtime/threads/{thread_id}/end",
                None,
                types.EndTaskStateV1,
                "ui",
            ),
        ]
    )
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
        for parameter, pattern in (
            ("package_id", "^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$"),
            ("thread_id", "^[0-9a-f-]{36}$"),
        ):
            if "{" + parameter + "}" in path:
                operation["parameters"] = [
                    {
                        "name": parameter,
                        "in": "path",
                        "required": True,
                        "schema": {"type": "string", "pattern": pattern},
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
    for model in (
        types.InstalledPluginPublicationV1,
        types.HostSnapshotV2,
        types.ConnectorDescriptorV2,
        types.RFEMDiagnosticV2,
        types.DiagnosticResponseV2,
    ):
        schema = model.model_json_schema(
            ref_template="#/components/schemas/{model}", mode="validation"
        )
        schemas.update(schema.pop("$defs", {}))
        schemas[model.__name__] = schema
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


def adapt_consumer_schema(schema, property_node=False):
    """Lossless validation normalization for typify; literal data stays intact."""
    if not isinstance(schema, dict):
        return deepcopy(schema)
    result = deepcopy(schema)
    if property_node:
        result.pop("title", None)
    if "$ref" in result:
        result["$ref"] = result["$ref"].replace("#/components/schemas/", "#/$defs/")
    if "const" in result:
        if "enum" in result and result["enum"] != [result["const"]]:
            raise ValueError("conflictingConstantEnumeration")
        result["enum"] = [result.pop("const")]
    for keyword in (
        "properties",
        "patternProperties",
        "$defs",
        "definitions",
        "dependentSchemas",
    ):
        if isinstance(result.get(keyword), dict):
            result[keyword] = {
                name: adapt_consumer_schema(
                    child, keyword in ("properties", "patternProperties")
                )
                for name, child in result[keyword].items()
            }
    for keyword in ("allOf", "anyOf", "oneOf", "prefixItems"):
        if isinstance(result.get(keyword), list):
            result[keyword] = [
                adapt_consumer_schema(child, property_node) for child in result[keyword]
            ]
    for keyword in (
        "items",
        "additionalItems",
        "additionalProperties",
        "unevaluatedItems",
        "unevaluatedProperties",
        "contains",
        "propertyNames",
        "not",
        "if",
        "then",
        "else",
        "contentSchema",
    ):
        if keyword in result:
            child = result[keyword]
            result[keyword] = (
                [adapt_consumer_schema(item, property_node) for item in child]
                if isinstance(child, list)
                else adapt_consumer_schema(child, property_node)
            )
    return result


def build_schema_bundle():
    # Owner OpenAPI retains const and titles. The consumer form is derived once
    # for every language from the exact same Pydantic definitions.
    schemas = {
        name: adapt_consumer_schema(schema)
        for name, schema in build_openapi()["components"]["schemas"].items()
    }
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "PluginRuntimeContractV2",
        "type": "object",
        "additionalProperties": False,
        "properties": {name: {"$ref": "#/$defs/" + name} for name in schemas},
        "$defs": schemas,
    }


def render_rust_consumer(bundle):
    passwords = []

    def scan(value):
        if isinstance(value, dict):
            if (
                value.get("type") == "string"
                and value.get("format") == "password"
                and value.get("writeOnly") is True
                and value not in passwords
            ):
                passwords.append(value)
            for child in value.values():
                scan(child)
        elif isinstance(value, list):
            for child in value:
                scan(child)

    scan(bundle)

    def rust_value(value):
        if isinstance(value, dict):
            return (
                "{ "
                + ", ".join(
                    key + " = " + rust_value(child) for key, child in value.items()
                )
                + " }"
            )
        if isinstance(value, list):
            return "[" + ", ".join(rust_value(child) for child in value) + "]"
        return json.dumps(value)

    conversions = ",\n".join(
        "        "
        + rust_value(shape)
        + " = crate::plugins::host::secrets::SecretValue: ?Display + ?FromStr"
        for shape in passwords
    )
    source = (
        '// Generated by Agent export_plugin_runtime_openapi.py; do not edit.\ntypify::import_types!(\n    schema = "resources/plugins/schemas/agent-control.schema.json",\n    convert = {\n'
        + conversions
        + "\n    },\n);\n"
    )
    for name in sorted(bundle["$defs"]):
        # Mechanical UpperCamelCase naming used by typify. All generated impls
        # compile against the official macro, which catches any naming drift.
        words = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
        words = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", words)
        rust_name = "".join(word.title() for word in words.split("_"))
        source += f'impl super::agent_contract_validation::sealed::Sealed for {rust_name} {{}}\nimpl super::agent_contract_validation::AgentControlModel for {rust_name} {{ const SCHEMA_NAME: &\'static str = "{name}"; }}\n'
    return subprocess.run(
        ["rustfmt", "--edition", "2021", "--emit", "stdout"],
        input=source,
        text=True,
        capture_output=True,
        check=True,
    ).stdout


if __name__ == "__main__":
    check = sys.argv[1:] == ["--check"]
    if sys.argv[1:] and not check:
        raise SystemExit("usage: export_plugin_runtime_openapi.py [--check]")
    bundle = build_schema_bundle()
    render = (
        lambda value: json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)
        + "\n"
    )
    outputs = {
        ROOT / "schema/plugin-runtime.openapi.json": render(build_openapi()),
        ROOT / "schema/plugin-runtime.schema.json": render(bundle),
        REPOSITORY
        / "apps/desktop/src-tauri/resources/plugins/schemas/agent-control.schema.json": render(
            bundle
        ),
        REPOSITORY
        / "apps/desktop/src-tauri/src/plugins/host/agent_contract_generated.rs": render_rust_consumer(
            bundle
        ),
    }
    for path, rendered in outputs.items():
        if check:
            if not path.exists() or path.read_text(encoding="utf-8") != rendered:
                raise SystemExit(f"plugin contract is out of date: {path.name}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(rendered, encoding="utf-8", newline="\n")
