"""Official market, installed catalog and signed presentation resources."""

import asyncio
import base64
import mimetypes
from time import time

import httpx

from app.agent.plugin_runtime.marketplace import refresh_official_market
from app.agent.plugin_runtime.package.installed import installed_metadata

from .common import _runtime
from .packages import _operation_view


def _project(runtime):
    preferences = runtime.preferences.read()
    packages = {
        package_id: {"id": package_id, "recommendedVersion": recommended,
                     "versions": [release.version for release in releases]}
        for package_id, (recommended, releases) in runtime.market.catalog().items()
    }
    for package in runtime.installed.packages():
        release = package.release
        metadata = installed_metadata(runtime.layout, package)
        qualified = f"{release.package_id}@{release.marketplace}"
        item = packages.setdefault(release.package_id, {"id": release.package_id, "versions": []})
        extension = metadata.manifest.get("extensions", {}).get("com.openai", {})
        native = metadata.manifest.get("extensions", {}).get("io.github.xiaoyugan666.native", {})
        item.update({
            "installedVersion": release.version,
            "enabled": preferences.values.get(("plugin", release.marketplace, release.package_id), False),
            "enablePending": package.initial_enable_version is not None,
            "componentsPrepared": runtime.installed.read_available(release) is not None,
            "hasSkills": bool(metadata.skills),
            "hasServers": bool(metadata.servers),
            "credentialFields": native.get("secretSlots", []),
            "interface": extension.get("interface", {}),
            "servers": [{"id": name, "enabled": preferences.values.get(("server", qualified, name), True)}
                        for name in metadata.servers],
        })
    return {"configurationVersion": preferences.version, "packages": list(packages.values())}


async def catalog(request):
    return await asyncio.to_thread(_catalog, _runtime(request))


async def refresh(request):
    runtime = _runtime(request)
    async with httpx.AsyncClient(timeout=15) as client:
        await refresh_official_market(runtime.market, client, int(time()))
    return await asyncio.to_thread(_catalog, runtime)


def _catalog(runtime):
    result = _project(runtime)
    latest = runtime.operations.latest_operations()
    for item in result["packages"]:
        if (record := latest.get(item["id"])) is not None:
            item["operation"] = _operation_view(record)
    return result


async def package(request):
    return await asyncio.to_thread(_package, _runtime(request), request.path_params["pluginId"])


def _package(runtime, plugin_id):
    item = next((item for item in _project(runtime)["packages"] if item["id"] == plugin_id), None)
    latest = runtime.operations.latest(plugin_id)
    if item is not None and latest is not None:
        item["operation"] = _operation_view(latest)
    return item


async def asset(request):
    return await asyncio.to_thread(_asset, _runtime(request), request.path_params["pluginId"],
                                   request.path_params["assetId"])


def _asset(runtime, plugin_id, role):
    item = runtime.operations.current(plugin_id)
    if item is None:
        return None
    metadata = installed_metadata(runtime.layout, item)
    interface = metadata.manifest.get("extensions", {}).get("com.openai", {}).get("interface", {})
    path = interface.get(role)
    if role not in {"composerIcon", "logo", "composerIconDark", "logoDark"} or not isinstance(path, str):
        return None
    path = path.removeprefix("./")
    content_type = mimetypes.guess_type(path)[0]
    if content_type not in {"image/png", "image/svg+xml", "image/jpeg", "image/webp"}:
        return None
    return {"dataUri": f"data:{content_type};base64," + base64.b64encode(metadata.read(path, maximum=512 * 1024)).decode()}
