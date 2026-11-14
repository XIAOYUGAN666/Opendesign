"""Installed plugin skill inventory and preview."""

from app.agent.plugin_runtime.package.installed import installed_metadata
from app.agent.plugin_runtime.skills.resolve import resolve_skill

from .common import _runtime


async def skills(request):
    runtime = _runtime(request)
    preferences = runtime.preferences.read()
    output = []
    requested = request.path_params.get("skillId")
    for item in runtime.installed.available_packages():
        release = item.release
        package_enabled = preferences.values.get(("plugin", release.marketplace, release.package_id), False)
        metadata = installed_metadata(runtime.layout, item)
        for skill in metadata.skills:
            if requested is not None and requested != skill.id:
                continue
            entry = {"id": skill.id, "title": skill.title, "pluginId": skill.plugin_id,
                     "description": skill.description,
                     "enabled": preferences.values.get(("skill", skill.plugin_id, skill.id), True),
                     "packageEnabled": package_enabled}
            if requested is not None:
                return {**entry, "content": resolve_skill(metadata.root, skill, metadata.files)}
            output.append(entry)
    return {"skills": output, "configurationVersion": preferences.version} if requested is None else None
