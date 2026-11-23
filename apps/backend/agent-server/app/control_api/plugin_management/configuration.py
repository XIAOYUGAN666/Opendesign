"""Plugin preference and ordinary configuration routes."""

import asyncio

from pydantic import BaseModel, ConfigDict, Field

from app.agent.plugin_runtime.configuration.model import ApprovalMode
from app.agent.plugin_runtime.marketplace import OFFICIAL_REPOSITORY_IDENTITY
from app.agent.plugin_runtime.mcp.credentials import slot_present
from app.agent.plugin_runtime.install.settings_actions import SettingsActionRequest, SettingsActions
from app.agent.plugin_runtime.package.installed import installed_metadata
from app.agent.plugin_runtime.package.trust import read_json

from .common import _body, _runtime


class ConfigurationPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    target: list[str]
    value: bool | ApprovalMode | None
    expectedVersion: int


class OrdinaryConfigurationPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    values: dict[str, str | int | float | bool | None]
    expectedRevision: int


class PreferenceSaved(BaseModel):
    version: int
    value: bool | ApprovalMode | None


class PluginConfigurationView(BaseModel):
    version: int
    configuration_schema: dict = Field(alias="schema")
    ordinarySchema: dict
    diagnosticsAvailable: bool
    settingsActions: SettingsActions | None = None
    settingsRevision: int
    values: dict
    secretSlots: list[dict]
    preferences: list[dict]


async def settings_action(request):
    body = await _body(request, SettingsActionRequest)
    return await _runtime(request).operations.run_settings_action(request.path_params["pluginId"], body)


class PluginServerTool(BaseModel):
    id: str
    description: str
    readOnly: bool
    enabled: bool


class PluginServerSettings(BaseModel):
    id: str
    displayName: str
    enabled: bool
    approval: ApprovalMode
    toolApprovals: dict[str, ApprovalMode]
    oauth: bool
    authorization: str | None = None
    toolsDiscovered: bool
    tools: list[PluginServerTool]


class PluginServersView(BaseModel):
    configurationVersion: int
    servers: list[PluginServerSettings]


def _single_server_preview(metadata):
    if len(metadata.servers) != 1 or "tool-preview.json" not in metadata.files:
        return {}
    return {item["name"]: item for item in read_json(metadata.read("tool-preview.json")).get("tools", [])}


async def configuration(request):
    plugin_id = request.path_params["pluginId"]
    runtime = _runtime(request)
    installed = await asyncio.to_thread(runtime.operations.current, plugin_id)
    if installed is None:
        return None
    release = installed.release
    identity = f"{plugin_id}@{release.marketplace}"
    enabled = ("plugin", release.marketplace, plugin_id)
    metadata = await asyncio.to_thread(installed_metadata, runtime.layout, installed)
    native = metadata.manifest.get("extensions", {}).get("io.github.xiaoyugan666.native", {})
    if request.method == "PATCH":
        body = await _body(request, ConfigurationPatch | OrdinaryConfigurationPatch)
        if isinstance(body, OrdinaryConfigurationPatch):
            schema = await asyncio.to_thread(runtime.package_settings.schema, metadata)
            ordinary = runtime.package_settings.ordinary_schema(schema, {slot["fieldId"] for slot in native.get("secretSlots", [])})
            revision = await asyncio.to_thread(runtime.package_settings.save, runtime.layout.package_data(release),
                                               ordinary, body.values, body.expectedRevision)
            if revision != body.expectedRevision:
                for name in metadata.servers:
                    runtime.sessions.configuration_changed(installed.installation_id, name)
                runtime.refresh_loaded_threads()
            return {"revision": revision}
        target = tuple(body.target)
        valid = target == enabled or (
            len(target) >= 3 and target[1] == identity and (
                target[0] == "skill" and target[2] in {skill.id for skill in metadata.skills}
                or target[0] == "subagent" and target[2] in {role.name for role in metadata.roles}
                or target[0] == "server" and target[2] in metadata.servers
                or target[0] == "tool" and target[2] in metadata.servers and len(target) >= 4
                and (
                    any(target[3] in entry["tools"] for thread in runtime.sessions.threads
                        for binding, entry in runtime.sessions.read_thread_status(thread).items()
                        if binding.plugin_id == identity and binding.server == target[2]
                        and binding.installation_id == installed.installation_id and binding.version == release.version)
                    or target[3] in await asyncio.to_thread(_single_server_preview, metadata)
                )
            )
        )
        if not valid:
            raise ValueError("invalidPreference")
        receipt = await asyncio.to_thread(runtime.preferences.save_preference, target, body.value, body.expectedVersion)
        if target[0] == "plugin" or target[0] == "server" and len(target) == 3:
            runtime.refresh_loaded_threads()
        return PreferenceSaved(version=receipt.version, value=receipt.value).model_dump()
    snapshot = runtime.preferences.read()
    schema = await asyncio.to_thread(runtime.package_settings.schema, metadata)
    secret_slots = []
    for slot in native.get("secretSlots", []):
        field = slot["fieldId"]
        configured = await asyncio.to_thread(slot_present, OFFICIAL_REPOSITORY_IDENTITY, plugin_id, field)
        secret_slots.append({"fieldId": field, "componentId": slot["componentId"], "configured": configured,
                             "requiredForEngineering": field in schema.get("required", []), "revision": snapshot.version})
    ordinary = runtime.package_settings.ordinary_schema(schema, {slot["fieldId"] for slot in secret_slots})
    settings_revision, values = await asyncio.to_thread(runtime.package_settings.read, runtime.layout.package_data(release), ordinary)
    setup = metadata.manifest.get("extensions", {}).get("ai.opendesign.desktop", {}).get("setup", {})
    return {"version": snapshot.version, "schema": schema, "ordinarySchema": ordinary,
            "diagnosticsAvailable": setup.get("diagnostics") is True,
            "settingsActions": SettingsActions.model_validate(setup["settings"]).model_dump()
            if "settings" in setup else None,
            "settingsRevision": settings_revision, "values": values, "secretSlots": secret_slots, "preferences": [
        {"target": target, "value": value} for target, value in snapshot.values.items()
        if target == enabled or target[1] == identity
    ]}


async def server_preferences(request):
    runtime = _runtime(request)
    package = await asyncio.to_thread(runtime.operations.current, request.path_params["pluginId"])
    if package is None:
        return None
    metadata = await asyncio.to_thread(installed_metadata, runtime.layout, package)
    release = package.release
    plugin_id = f"{release.package_id}@{release.marketplace}"
    preferences = runtime.preferences.read()
    catalog = {}
    names = {}
    for thread in runtime.sessions.threads:
        for binding, status in runtime.sessions.read_thread_status(thread).items():
            if (binding.installation_id == package.installation_id
                    and binding.version == release.version and status["ready"]):
                catalog.setdefault(binding.server, {}).update(status["tools"])
                if server_name := status.get("serverName"):
                    names[binding.server] = server_name
    # Published previews have no server identifier. They can be attributed
    # unambiguously only when the package declares a single server.
    preview = await asyncio.to_thread(_single_server_preview, metadata)

    output = []
    interface = metadata.manifest.get("extensions", {}).get("com.openai", {}).get("interface", {})
    single_server_name = interface.get("displayName") if len(metadata.servers) == 1 else None
    remote_auth = metadata.manifest.get("extensions", {}).get("ai.opendesign.desktop", {}).get("remoteMcp", {})
    for name, declaration in metadata.servers.items():
        target = ("server", plugin_id, name)
        oauth = remote_auth.get(name, {}).get("type") == "oauth"
        authorization = runtime.oauth.states.get((package.installation_id, name, declaration.get("url"))) if oauth else None
        discovered = catalog.get(name)
        tools = []
        for tool_name in sorted(discovered if discovered is not None else preview):
            if discovered is None:
                declaration_tool = preview[tool_name]
                description = declaration_tool.get("description") or ""
                read_only = declaration_tool.get("annotations", {}).get("readOnlyHint") is True
            else:
                descriptor = discovered[tool_name].descriptor
                description = descriptor.description or ""
                read_only = descriptor.annotations is not None and descriptor.annotations.read_only_hint is True
            tools.append({
                "id": tool_name, "description": description, "readOnly": read_only,
                "enabled": preferences.values.get(("tool", plugin_id, name, tool_name), True),
            })
        tool_approvals = {
            key[3]: value for key, value in preferences.values.items()
            if len(key) == 5 and key[:3] == ("tool", plugin_id, name) and key[-1] == "approval"
        }
        display_name = single_server_name or names.get(name) or name
        output.append({"id": name, "displayName": display_name, "enabled": preferences.values.get(target, True),
                       "approval": preferences.values.get((*target, "approval"), "auto"),
                       "toolApprovals": tool_approvals, "oauth": oauth, "authorization": authorization,
                       "toolsDiscovered": discovered is not None, "tools": tools})
    return PluginServersView.model_validate({"configurationVersion": preferences.version, "servers": output}).model_dump()
