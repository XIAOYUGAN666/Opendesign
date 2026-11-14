"""Authorize one installed remote MCP server."""

import asyncio

from app.agent.plugin_runtime.package.installed import installed_metadata

from .common import _runtime


async def authorize_server(request):
    runtime = _runtime(request)
    item = await asyncio.to_thread(runtime.operations.current, request.path_params["pluginId"])
    if item is None:
        return None
    metadata = await asyncio.to_thread(installed_metadata, runtime.layout, item)
    server_id = request.path_params["serverId"]
    server = metadata.servers.get(server_id)
    extension = metadata.manifest.get("extensions", {}).get("ai.opendesign.desktop", {})
    auth = extension.get("remoteMcp", {}).get(server_id, {})
    if server is None or auth.get("type") != "oauth":
        return None
    identity = item.installation_id, server_id, server["url"]

    def refresh_authorized_session():
        runtime.sessions.invalidate(item.installation_id, server_id)
        runtime.refresh_loaded_threads()

    runtime.oauth.start(identity, server, auth, refresh_authorized_session)
    return {"state": runtime.oauth.states[identity]}
