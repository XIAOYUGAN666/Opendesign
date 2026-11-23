"""Agent-owned role inventory for the settings and role picker."""

import asyncio

from pydantic import BaseModel

from app.agent.plugin_runtime.package.installed import installed_metadata
from app.agent.plugin_runtime.subagents.definition import ToolReference

from .common import _runtime


class PluginSubagentSummary(BaseModel):
    name: str
    description: str
    enabled: bool


class PluginSubagentDetail(PluginSubagentSummary):
    instructions: str
    model: str
    reasoningEffort: str | None
    tools: tuple[ToolReference, ...]
    packageEnabled: bool
    configurationVersion: int


class PluginSubagentsView(BaseModel):
    configurationVersion: int
    packageEnabled: bool
    roles: list[PluginSubagentSummary]


async def subagents(request):
    return await asyncio.to_thread(
        _subagents, _runtime(request), request.path_params["pluginId"],
        request.path_params.get("roleName"),
    )


def _subagents(runtime, package_id, requested):
    package = runtime.operations.current(package_id)
    if package is None:
        return None
    release = package.release
    plugin_id = f"{package_id}@{release.marketplace}"
    metadata = installed_metadata(runtime.layout, package)
    snapshot = runtime.preferences.read()
    package_enabled = snapshot.values.get(("plugin", release.marketplace, package_id), False)
    roles = []
    for role in metadata.roles:
        if requested is not None and requested != role.name:
            continue
        summary = PluginSubagentSummary(
            name=role.name, description=role.description,
            enabled=snapshot.values.get(("subagent", plugin_id, role.name), True),
        )
        if requested is not None:
            return PluginSubagentDetail(
                **summary.model_dump(), instructions=role.instructions,
                model=role.model, reasoningEffort=role.reasoning_effort, tools=role.tools,
                packageEnabled=package_enabled, configurationVersion=snapshot.version,
            ).model_dump(mode="json")
        roles.append(summary)
    if requested is not None:
        return None
    return PluginSubagentsView(
        configurationVersion=snapshot.version, packageEnabled=package_enabled, roles=roles,
    ).model_dump(mode="json")
