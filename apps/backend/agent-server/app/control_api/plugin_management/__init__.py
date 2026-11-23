"""Management routes for the installed Agent plugin runtime."""

from starlette.routing import Route

from .catalog import asset, catalog, package, refresh
from .common import _authorized
from .configuration import ConfigurationPatch, PreferenceSaved, configuration, server_preferences, settings_action
from .credential_slots import credential_slot
from .mcp_status import ThreadMcpServer, ThreadMcpState, mcp_status, subscription
from .oauth import authorize_server
from .packages import OperationAction, OperationRequest, PluginOperationView, action, diagnose, operation, operations, preview
from .skills import skills
from .subagents import subagents


routes = [
    Route("/plugin-runtime/catalog", _authorized(catalog), methods=["GET"]),
    Route("/plugin-runtime/catalog/refresh", _authorized(refresh), methods=["POST"]),
    Route("/plugin-runtime/packages/{pluginId}", _authorized(package), methods=["GET"]),
    Route("/plugin-runtime/packages/{pluginId}/assets/{assetId}", _authorized(asset), methods=["GET"]),
    Route("/plugin-runtime/packages/{pluginId}/operations", _authorized(operations), methods=["POST"]),
    Route("/plugin-runtime/packages/{pluginId}/uninstall-preview", _authorized(preview), methods=["GET"]),
    Route("/plugin-runtime/packages/{pluginId}/diagnostics", _authorized(diagnose), methods=["POST"]),
    Route("/plugin-runtime/packages/{pluginId}/configuration", _authorized(configuration), methods=["GET", "PATCH"]),
    Route("/plugin-runtime/packages/{pluginId}/settings-actions", _authorized(settings_action), methods=["POST"]),
    Route("/plugin-runtime/operations/{operationId}", _authorized(operation), methods=["GET"]),
    Route("/plugin-runtime/operations/{operationId}/actions", _authorized(action), methods=["POST"]),
    Route("/plugin-runtime/skills", _authorized(skills), methods=["GET"]),
    Route("/plugin-runtime/skills/{skillId}", _authorized(skills), methods=["GET"]),
    Route("/plugin-runtime/packages/{pluginId}/subagents", _authorized(subagents), methods=["GET"]),
    Route("/plugin-runtime/packages/{pluginId}/subagents/{roleName}", _authorized(subagents), methods=["GET"]),
    Route("/plugin-runtime/threads/{threadId}/mcp", _authorized(mcp_status), methods=["GET"]),
    Route("/plugin-runtime/threads/{threadId}/mcp/subscriptions/{subscriptionId}", _authorized(subscription), methods=["PUT", "DELETE"]),
    Route("/plugin-runtime/packages/{pluginId}/credential-slots/{slotId}/validate", _authorized(credential_slot, "control"), methods=["POST", "PUT"]),
    Route("/plugin-runtime/packages/{pluginId}/servers/{serverId}/oauth", _authorized(authorize_server), methods=["POST"]),
    Route("/plugin-runtime/packages/{pluginId}/servers", _authorized(server_preferences), methods=["GET"]),
]
