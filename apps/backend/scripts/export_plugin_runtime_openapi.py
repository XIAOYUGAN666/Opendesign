"""Export plugin management and chat execution HTTP contracts."""

import json
import re
import sys
from pathlib import Path

from pydantic import TypeAdapter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.interfaces.langgraph.routes.plugin_management import routes
from src.interfaces.langgraph.routes.plugin_management.configuration import (
    ConfigurationPatch, OrdinaryConfigurationPatch, PluginConfigurationView, PluginServersView, PreferenceSaved,
)
from src.agent.plugins.install.settings_actions import SettingsActionRequest, SettingsActionResult
from src.interfaces.langgraph.routes.plugin_management.mcp_status import ThreadMcpState
from src.interfaces.langgraph.routes.plugin_management.packages import OperationAction, OperationRequest, PluginDiagnostic, PluginOperationView
from src.interfaces.langgraph.routes.plugin_management.subagents import PluginSubagentDetail, PluginSubagentsView
from src.interfaces.langgraph.routes.thread_execution import routes as execution_routes
from src.interfaces.langgraph.routes.subagents import (
    ResumeSubagentApproval, RoleOptions, SubagentDetail, SubagentList, SubagentView,
    routes as subagent_routes,
)
from src.interfaces.langgraph.thread_execution_contract import (
    EndTaskRequestV1, EndTaskResultV1, EndTaskStateV1, RootPauseRequest, RootPauseState, SteerInput, SteerOutput,
)

PACKAGE = "/plugin-runtime/packages/{pluginId}"
OPERATION = "/plugin-runtime/operations/{operationId}"
THREAD_MCP = "/plugin-runtime/threads/{threadId}/mcp"
THREAD_EXECUTION = "/threads/{thread_id}/execution/end"
ROOT_PAUSE = "/threads/{thread_id}/execution/{logical_turn_id}/pause"
SUBAGENTS = "/threads/{threadId}/subagents"

TYPED = {
    ("POST", PACKAGE + "/operations"): (OperationRequest, PluginOperationView),
    ("POST", PACKAGE + "/diagnostics"): (None, PluginDiagnostic),
    ("GET", OPERATION): (None, PluginOperationView),
    ("POST", OPERATION + "/actions"): (OperationAction, PluginOperationView),
    ("PATCH", PACKAGE + "/configuration"): (ConfigurationPatch | OrdinaryConfigurationPatch, PreferenceSaved | dict[str, int]),
    ("GET", PACKAGE + "/configuration"): (None, PluginConfigurationView),
    ("POST", PACKAGE + "/settings-actions"): (SettingsActionRequest, SettingsActionResult),
    ("GET", PACKAGE + "/servers"): (None, PluginServersView),
    ("GET", PACKAGE + "/subagents"): (None, PluginSubagentsView),
    ("GET", PACKAGE + "/subagents/{roleName}"): (None, PluginSubagentDetail),
    ("GET", THREAD_MCP): (None, ThreadMcpState),
    ("POST", THREAD_EXECUTION): (EndTaskRequestV1, EndTaskResultV1),
    ("GET", THREAD_EXECUTION): (None, EndTaskStateV1),
    ("GET", ROOT_PAUSE): (None, RootPauseState),
    ("POST", ROOT_PAUSE): (RootPauseRequest, RootPauseState),
    ("POST", "/threads/{thread_id}/execution/steer"): (SteerInput, SteerOutput),
    ("GET", SUBAGENTS): (None, SubagentList),
    ("GET", "/subagent-roles"): (None, RoleOptions),
    ("GET", SUBAGENTS + "/{taskId}"): (None, SubagentDetail),
    ("POST", SUBAGENTS + "/{taskId}/approval"): (ResumeSubagentApproval, SubagentView),
}


def build_openapi():
    schemas = {}
    paths = {}

    def schema(model):
        result = TypeAdapter(model).json_schema(ref_template="#/components/schemas/{model}")
        schemas.update(result.pop("$defs", {}))
        if hasattr(model, "model_fields"):
            schemas[model.__name__] = result
            return {"$ref": "#/components/schemas/" + model.__name__}
        return result

    for route in [*routes, *execution_routes, *subagent_routes]:
        path = route.path_format
        path_item = paths.setdefault(path, {})
        for method in sorted(route.methods - {"HEAD"}):
            request, response = TYPED.get((method, path), (None, dict))
            role = "control" if "/credential-slots/" in path else "ui"
            operation = {
                "security": [{role + "Bearer": []}],
                "responses": {"200": {"description": "Successful response", "content": {
                    "application/json": {"schema": schema(response)},
                }}},
            }
            params = re.findall(r"\{([^}]+)\}", path)
            if params:
                operation["parameters"] = [
                    {"name": name, "in": "path", "required": True, "schema": {"type": "string"}}
                    for name in params
                ]
            if request is not None:
                operation["requestBody"] = {"required": True, "content": {"application/json": {"schema": schema(request)}}}
            path_item[method.lower()] = operation

    return {
        "openapi": "3.1.0",
        "info": {"title": "Plugin and Thread Management", "version": "2.0.0"},
        "paths": paths,
        "components": {"schemas": schemas, "securitySchemes": {
            role + "Bearer": {"type": "http", "scheme": "bearer"} for role in ("ui", "control")
        }},
    }


def build_schema_bundle(openapi):
    schemas = json.dumps(openapi["components"]["schemas"]).replace("#/components/schemas/", "#/$defs/")
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "$defs": json.loads(schemas)}


if __name__ == "__main__":
    check = sys.argv[1:] == ["--check"]
    if sys.argv[1:] and not check:
        raise SystemExit("usage: export_plugin_runtime_openapi.py [--check]")
    contract = build_openapi()
    outputs = {"plugin-runtime.openapi.json": contract, "plugin-runtime.schema.json": build_schema_bundle(contract)}
    for name, value in outputs.items():
        path = ROOT / "schema" / name
        rendered = json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        if check and path.read_text(encoding="utf-8") != rendered:
            raise SystemExit(f"plugin contract is out of date: {name}")
        if not check:
            path.write_text(rendered, encoding="utf-8", newline="\n")
