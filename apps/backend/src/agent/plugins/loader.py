"""Resolve effective plugin policy from the already-loaded configuration."""

from .configuration.model import PreferenceSnapshot


def effective_enabled(
    configuration: PreferenceSnapshot,
    marketplace: str,
    package_id: str,
    *,
    skill: str | None = None,
    server: str | None = None,
    tool: str | None = None,
) -> bool:
    values = configuration.values
    if values.get(("plugin", marketplace, package_id), False) is not True:
        return False
    plugin_id = f"{package_id}@{marketplace}"
    if skill is not None and values.get(("skill", plugin_id, skill), True) is not True:
        return False
    if server is not None and values.get(("server", plugin_id, server), True) is not True:
        return False
    return tool is None or values.get(("tool", plugin_id, server, tool), True) is True


def effective_approval(
    configuration: PreferenceSnapshot, plugin_id: str, server: str, tool: str
) -> str:
    values = configuration.values
    tool_policy = values.get(("tool", plugin_id, server, tool, "approval"))
    server_policy = values.get(("server", plugin_id, server, "approval"))
    return str(tool_policy or server_policy or "auto")
