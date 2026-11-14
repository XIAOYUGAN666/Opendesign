"""Plugin preference and ordinary configuration routes."""

import asyncio

from pydantic import BaseModel, ConfigDict

from app.agent.plugin_runtime.marketplace import OFFICIAL_REPOSITORY_IDENTITY
from app.agent.plugin_runtime.mcp.credentials import slot_present
from app.agent.plugin_runtime.package.installed import installed_metadata

from .common import _body, _runtime


class ConfigurationPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    target: list[str]
    value: bool | str | None
    expectedVersion: int


class OrdinaryConfigurationPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    values: dict[str, str | int | float | bool | None]
    expectedRevision: int


class PreferenceSaved(BaseModel):
    version: int
    value: bool | str | None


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
                    runtime.sessions.invalidate(installed.installation_id, name)
                runtime.refresh_loaded_threads()
            return {"revision": revision}
        target = tuple(body.target)
        valid = target == enabled or (
            len(target) >= 3 and target[1] == identity and (
                target[0] == "skill" and target[2] in {skill.id for skill in metadata.skills}
                or target[0] == "server" and target[2] in metadata.servers
                or target[0] == "tool" and target[2] in metadata.servers and len(target) >= 4
                and any(target[3] in entry["tools"] for thread in runtime.sessions.threads
                        for binding, entry in runtime.sessions.read_thread_status(thread).items()
                        if binding.plugin_id == identity and binding.server == target[2]
                        and binding.installation_id == installed.installation_id and binding.version == release.version)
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
    for thread in runtime.sessions.threads:
        for binding, status in runtime.sessions.read_thread_status(thread).items():
            if binding.installation_id == package.installation_id and binding.version == release.version:
                catalog.setdefault(binding.server, {}).update(status["tools"])
    output = []
    remote_auth = metadata.manifest.get("extensions", {}).get("ai.opendesign.desktop", {}).get("remoteMcp", {})
    for name, declaration in metadata.servers.items():
        target = ("server", plugin_id, name)
        oauth = remote_auth.get(name, {}).get("type") == "oauth"
        authorization = runtime.oauth.states.get((package.installation_id, name, declaration.get("url"))) if oauth else None
        output.append({"id": name, "enabled": preferences.values.get(target, True),
                       "approval": preferences.values.get((*target, "approval"), "auto"),
                       "oauth": oauth, "authorization": authorization,
                       "tools": [{"id": tool_name, "description": tool.descriptor.description or "",
                                  "enabled": preferences.values.get(("tool", plugin_id, name, tool_name), True),
                                  "approval": preferences.values.get(("tool", plugin_id, name, tool_name, "approval"))}
                                 for tool_name, tool in sorted(catalog.get(name, {}).items())]})
    return {"configurationVersion": preferences.version, "servers": output}
