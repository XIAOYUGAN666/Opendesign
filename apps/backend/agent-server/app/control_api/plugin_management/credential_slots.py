"""Native credential slot verification against installed signed packages."""

import asyncio

from app.agent.plugin_runtime.marketplace import OFFICIAL_REPOSITORY_IDENTITY
from app.agent.plugin_runtime.package.installed import installed_metadata

from .common import _runtime


async def credential_slot(request):
    runtime = _runtime(request)
    item = await asyncio.to_thread(runtime.operations.current, request.path_params["pluginId"])
    if item is None:
        return None
    metadata = await asyncio.to_thread(installed_metadata, runtime.layout, item)
    extension = metadata.manifest.get("extensions", {}).get("io.github.xiaoyugan666.native", {})
    field = request.path_params["slotId"]
    if field not in {slot["fieldId"] for slot in extension.get("secretSlots", [])}:
        return None
    if request.method == "PUT":
        for name in metadata.servers:
            runtime.sessions.invalidate(item.installation_id, name)
        runtime.refresh_loaded_threads()
        return {"ok": True}
    return {"source": OFFICIAL_REPOSITORY_IDENTITY, "packageId": item.release.package_id, "slotId": field}
