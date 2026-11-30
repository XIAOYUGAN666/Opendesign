"""Bind signed role declarations to the same admitted package and tool catalog."""

from dataclasses import dataclass

from src.agent.plugins.marketplace import manifest_interface
from src.agent.plugins.package.installed import installed_metadata
from .definition import PluginRole


@dataclass(frozen=True, slots=True)
class AdmittedRole:
    plugin_id: str | None
    version: str | None
    installation_id: str | None
    definition: PluginRole
    source_name: str | None = None

    @property
    def id(self) -> str:
        return f"{self.plugin_id}:{self.definition.name}" if self.plugin_id else self.definition.name

    def tool_entries(self, catalog):
        declared = {
            (f"{self.installation_id}.{tool.server}", tool.name)
            for tool in self.definition.tools
        }
        return tuple(
            entry for entry in catalog.tools_by_adapter_name.values()
            if (entry.connector_instance_id, entry.native_tool_name) in declared
        )


def capture_plugin_roles(runtime, admitted) -> tuple[AdmittedRole, ...]:
    preferences = admitted.preferences or {}
    roles = []
    for package in admitted.packages:
        release = package.release
        if not preferences.get(("plugin", release.marketplace, release.package_id), False):
            continue
        identity = f"{release.package_id}@{release.marketplace}"
        metadata = installed_metadata(runtime.layout, package)
        label = manifest_interface(metadata.manifest).get("displayName") or release.package_id
        for role in metadata.roles:
            if preferences.get(("subagent", identity, role.name), True):
                roles.append(AdmittedRole(identity, release.version, package.installation_id, role, label))
    return tuple(roles)
