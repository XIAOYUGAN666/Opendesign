"""Resolve package-owned MCP declarations from the current installation."""

import asyncio
from contextlib import asynccontextmanager

import httpx2

from ..configuration.package_settings import CONFIGURATION_ENV
from ..marketplace import OFFICIAL_REPOSITORY_IDENTITY
from ..package.installed import installed_metadata
from .credentials import read_slot
from .session_pool import ServerBinding
from .transport import connect_https, connect_stdio


def resolve_servers(layout, packages, preferences):
    for package in packages:
        release = package.release
        plugin_id = f"{release.package_id}@{release.marketplace}"
        if not preferences.values.get(("plugin", release.marketplace, release.package_id), False):
            continue
        metadata = installed_metadata(layout, package)
        extensions = metadata.manifest.get("extensions", {})
        credentials = extensions.get("ai.opendesign.desktop", {}).get("credentialEnvironment", {})
        secret_slots = extensions.get("io.github.xiaoyugan666.native", {}).get("secretSlots", [])
        for name, declaration in metadata.servers.items():
            if preferences.values.get(("server", plugin_id, name), True):
                yield ServerBinding(
                    package.installation_id, release.version, name, "", plugin_id,
                    catalog_cacheable=(declaration["type"] == "stdio" and not credentials.get(name) and not secret_slots),
                )


@asynccontextmanager
async def connect_installed_server(layout, package, binding, oauth, settings):
    metadata = await asyncio.to_thread(installed_metadata, layout, package)
    declaration = metadata.servers[binding.server]
    if declaration["type"] == "streamable-http":
        extension = metadata.manifest.get("extensions", {}).get("ai.opendesign.desktop", {})
        auth = extension["remoteMcp"][binding.server]
        if auth["type"] == "oauth":
            async with oauth.connect((package.installation_id, binding.server, declaration["url"]), declaration, auth) as tools:
                yield tools
            return
        async with (
            httpx2.AsyncClient(headers=declaration.get("headers"), follow_redirects=False) as client,
            connect_https(declaration["url"], client) as tools,
        ):
            yield tools
        return

    env = await asyncio.to_thread(_stdio_environment, layout, package.release, metadata, binding.server, settings)
    command = declaration["command"]
    # Native document I/O and solver calls can outlast the shared MCP session deadline.
    tool_timeout = 120 if package.release.package_id in {"dlubal-rfem", "rhino"} else None
    async with connect_stdio(
        metadata.root, command, declaration.get("args", []),
        metadata.files[command[2:]], env, tool_timeout=tool_timeout,
    ) as tools:
        yield tools


def _stdio_environment(layout, release, metadata, server, settings):
    data = layout.package_data(release)
    data.mkdir(parents=True, exist_ok=True)
    env = {"PLUGIN_DATA": str(data), "PYTHONDONTWRITEBYTECODE": "1"}
    if (configuration := settings.process_configuration(metadata, data)) is not None:
        env[CONFIGURATION_ENV] = configuration
    extension = metadata.manifest.get("extensions", {}).get("ai.opendesign.desktop", {})
    slots = extension.get("credentialEnvironment", {}).get(server, {})
    declared_slots = {
        item["fieldId"] for item in metadata.manifest.get("extensions", {})
        .get("io.github.xiaoyugan666.native", {}).get("secretSlots", [])
    }
    for variable, field in slots.items():
        if (field not in declared_slots or not variable.startswith("PLUGIN_")
                or variable.upper() in {"PLUGIN_DATA", CONFIGURATION_ENV}
                or not variable.isascii() or not variable.replace("_", "").isalnum()):
            raise ValueError("invalidCredentialEnvironment")
        value = read_slot(OFFICIAL_REPOSITORY_IDENTITY, release.package_id, field)
        if value is not None:
            env[variable] = value.decode("utf-8")
    return env
