"""Safe navigation hints from real Registry references, never maintenance grants."""

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import ValidationError

from app.agent.plugin_runtime.registry import PluginRegistry, PluginRuntimeError
from app.agent.plugin_runtime.preferences import PluginPreferences, PublicPluginPreferenceStoreAdapter
from app.agent.plugin_runtime.types import PluginToolsV2
from app.control_api import plugin_runtime as api
from tests.agent.test_plugin_preferences import Store
from tests.integration.test_plugin_maintenance_race import ready_registry, maintenance
from tests.integration.test_plugin_runtime_control_api import application  # noqa: F401


async def pin_asset(registry, thread, reference):
    host, revision, previews = await registry.capture_candidates()
    await registry.pin_inputs(thread, reference, host, revision, (), expected_previews=previews)


@pytest.mark.asyncio
async def test_disabled_asset_scope_remains_visible_until_cleanup_releases_it():
    registry, initial = await ready_registry(state="unknown")
    identity = initial.connectors[0].identity
    thread = str(uuid4())
    await pin_asset(registry, thread, "asset-only")
    request = maintenance(registry, initial.connectors[0])
    assert (await registry.begin_maintenance(request)).threadIds == []
    request = request.model_copy(update={"operationId": str(uuid4()), "action": "uninstall"})
    assert (await registry.begin_maintenance(request)).threadIds == [thread]
    await registry.replace(initial.model_copy(update={"revision": 2, "connectors": [],
        "installations": [initial.installations[0].model_copy(update={"enabled": False})]}))
    await registry.close_scope("asset-only")
    preview, threads = await registry.preview_with_active_threads(identity)
    assert preview.publication.identity == identity
    assert threads == [thread]
    await registry.release_scope("asset-only")
    assert (await registry.preview_with_active_threads(identity))[1] == []


@pytest.mark.asyncio
async def test_projection_sorts_deduplicates_and_bounds_real_scope_references():
    registry, initial = await ready_registry()
    identity = initial.connectors[0].identity
    threads = [str(UUID(int=i)) for i in range(1, 66)]
    for index, thread in enumerate(reversed(threads)):
        await pin_asset(registry, thread, f"asset-{index}")
    await registry.acquire_scope(SimpleNamespace(reference="callable-duplicate", thread_id=threads[0],
        _plugins=(SimpleNamespace(descriptor=initial.connectors[0]),)))
    assert (await registry.preview_with_active_threads(identity))[1] == threads[:64]
    decision = await registry.begin_maintenance(maintenance(registry, initial.connectors[0]).model_copy(update={"action": "update"}))
    assert decision.status == "busy" and decision.threadIds == threads[:64]


@pytest.mark.asyncio
async def test_projection_rejects_missing_or_other_source_publication():
    registry, initial = await ready_registry()
    identity = initial.connectors[0].identity
    with pytest.raises(PluginRuntimeError, match="missingValidatedPublication"):
        await PluginRegistry().preview_with_active_threads(identity)
    other_source = identity.model_copy(update={"sourceIdentity": "github:other/repository"})
    with pytest.raises(PluginRuntimeError, match="publicationChanged"):
        await registry.preview_with_active_threads(other_source)
    await pin_asset(registry, str(uuid4()), "unrelated-source")
    # A foreign-source reference with the same package name must never leak.
    registry._scope_assets["unrelated-source"] = (registry.resource(initial.connectors[0]).model_copy(update={"identity": other_source}),)
    assert (await registry.preview_with_active_threads(identity))[1] == []


@pytest.mark.asyncio
async def test_unknown_background_with_no_scope_is_not_a_maintenance_grant():
    registry, initial = await ready_registry(state="unknown")
    assert (await registry.preview_with_active_threads(initial.connectors[0].identity))[1] == []
    assert (await registry.begin_maintenance(maintenance(registry, initial.connectors[0]))).status == "unverifiable"


@pytest.mark.asyncio
async def test_authenticated_package_get_projects_only_safe_threads(application, monkeypatch):
    registry, initial = await ready_registry()
    monkeypatch.setattr(api.get_plugin_runtime_composition(), "registry", registry)
    prefs = PluginPreferences(PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())), asyncio.Lock())

    @asynccontextmanager
    async def public_store():
        yield prefs

    monkeypatch.setattr(api, "public_preferences", public_store)
    thread = str(uuid4())
    await pin_asset(registry, thread, "http-asset")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(application), base_url="http://127.0.0.1:8199") as client:
        path = "/plugin-runtime/packages/dlubal-rfem/tools"
        assert (await client.get(path, headers={"authorization": "Bearer runtime-test"})).status_code == 403
        result = await client.get(path, headers={"authorization": "Bearer ui-test"})
        assert result.status_code == 200
        assert result.json()["activeThreadIds"] == [thread]
        assert set(result.json()) == {"schemaVersion", "identity", "revision", "toolCatalogDigest", "tools", "activeThreadIds"}
        assert initial.connectors[0].bearerToken.get_secret_value() not in result.text
        missing = await client.get("/plugin-runtime/packages/not-installed/tools", headers={"authorization": "Bearer ui-test"})
        assert missing.status_code == 409
        assert missing.json() == {"error": {"category": "missingValidatedPublication"}}


def test_thread_projection_contract_requires_bounded_uuid_ids():
    value = dict(schemaVersion=2, identity={"packageId": "dlubal-rfem", "sourceIdentity": "github:XIAOYUGAN666/opendesign-plugins"},
        revision=1, toolCatalogDigest="sha256:" + "a" * 64, tools=[], activeThreadIds=[str(uuid4()) for _ in range(64)])
    assert len(PluginToolsV2.model_validate(value).activeThreadIds) == 64
    for invalid in (["raw/local/path"], [str(uuid4()) for _ in range(65)]):
        with pytest.raises(ValidationError):
            PluginToolsV2.model_validate({**value, "activeThreadIds": invalid})
