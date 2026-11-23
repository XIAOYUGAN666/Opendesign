"""Installed plugin skill inventory and preview."""

import asyncio

from app.agent.plugin_runtime.package.installed import installed_metadata
from app.agent.plugin_runtime.skills.resolve import resolve_skill

from .common import _runtime


async def skills(request):
    return await asyncio.to_thread(_skills, _runtime(request), request.path_params.get("skillId"))


def _skills(runtime, requested):
    preferences = runtime.preferences.read()
    output = []
    for item in runtime.installed.available_packages():
        release = item.release
        package_enabled = preferences.values.get(("plugin", release.marketplace, release.package_id), False)
        metadata = installed_metadata(runtime.layout, item)
        for skill in metadata.skills:
            if requested is not None and requested != skill.id:
                continue
            entry = {"id": skill.id, "title": skill.display_name, "pluginId": skill.plugin_id,
                     "description": skill.description,
                     "enabled": preferences.values.get(("skill", skill.plugin_id, skill.id), True),
                     "packageEnabled": package_enabled}
            if requested is not None:
                return {**entry, "content": resolve_skill(metadata.root, skill, metadata.files)}
            output.append(entry)
    return {"skills": output, "configurationVersion": preferences.version} if requested is None else None
