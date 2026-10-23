"""Safe navigation hints from real Registry references, never maintenance grants."""

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import ValidationError

from app.agent.plugin_runtime.preferences import (
    PluginPreferences,
    PublicPluginPreferenceStoreAdapter,
)
from app.agent.plugin_runtime.registry import PluginRegistry, PluginRuntimeError
from app.agent.plugin_runtime.types import MaintenanceCompletionV1, PluginToolsV2
from app.control_api import plugin_runtime as api
from tests.agent.test_plugin_preferences import Store
from tests.integration.test_plugin_maintenance_race import maintenance, ready_registry
from tests.integration.test_plugin_runtime_control_api import application  # noqa: F401


async def pin_asset(registry, thread, reference):
    host, revision, previews = await registry.capture_candidates()
    await registry.pin_inputs(thread, reference, host, revision, (), expected_previews=previews)


@pytest.mark.asyncio
async def test_exact_snapshot_ack_recovery_never_refreshes_lease_observation_or_scope():
    now = [100.0]
    registry, initial = await ready_registry(clock=lambda: now[0])
    thread = str(uuid4())
    await pin_asset(registry, thread, "snapshot-ack-scope")
    expires = registry.expires_at
    observations = dict(registry._observations)
    now[0] += 31

    # The first response was lost after commit. This is only an ACK read;
    # neither an expired lease nor an old idle observation becomes fresh.
    await registry.require_snapshot_receipt(initial.model_copy(deep=True))
    assert registry.expires_at == expires
    assert registry._observations == observations
    assert (await registry.preview_with_active_threads(initial.connectors[0].identity))[1] == [thread]
    assert not (await registry.status())["leaseActive"]
    with pytest.raises(PluginRuntimeError, match="^leaseExpired$"):
        await registry.resource_connection(registry.resource(initial.connectors[0]))
    changed = initial.model_copy(update={"installations": [
        initial.installations[0].model_copy(update={"enabled": False})]})
    with pytest.raises(PluginRuntimeError, match="^staleRevision$"):
        await registry.require_snapshot_receipt(changed)
    newer = initial.model_copy(update={"revision": 2})
    await registry.replace(newer)
    with pytest.raises(PluginRuntimeError, match="^staleRevision$"):
        await registry.require_snapshot_receipt(initial)


@pytest.mark.asyncio
async def test_snapshot_ack_recovery_does_not_repeat_discovery_or_scope_settlement(application, monkeypatch):  # noqa: F811 - imported pytest fixture
    registry, initial = await ready_registry()
    monkeypatch.setattr(api.get_plugin_runtime_composition(), "registry", registry)

    async def unexpected_settlement():
        pytest.fail("an exact ACK recovery must not settle or replay the logical task")

    @asynccontextmanager
    async def unexpected_discovery(*args, **kwargs):
        pytest.fail("an exact ACK recovery must not repeat MCP discovery")
        yield  # pragma: no cover

    monkeypatch.setattr(api, "settle_existing_scopes", unexpected_settlement)
    monkeypatch.setattr(api, "discover_connector", unexpected_discovery)
    from tests.agent.test_plugin_contract_schema import snapshot
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=application), base_url="http://127.0.0.1:8199") as client:
        response = await client.post("/plugin-runtime/host-snapshot", headers={"Authorization": "Bearer runtime-test"}, json=snapshot())
    assert response.status_code == 200, response.text
    assert response.json()["revision"] == initial.revision


@pytest.mark.asyncio
async def test_snapshot_ack_includes_transport_secret_and_never_clears_a_drain():
    from pydantic import SecretStr

    registry, initial = await ready_registry()
    descriptor = initial.connectors[0]
    changed = initial.model_copy(update={"connectors": [descriptor.model_copy(
        update={"bearerToken": SecretStr("other-transport-" + "a" * 40)})]})
    with pytest.raises(PluginRuntimeError, match="^staleRevision$"):
        await registry.require_snapshot_receipt(changed)
    await registry.drain(descriptor.connectorInstanceId, descriptor.generation)
    await registry.require_snapshot_receipt(initial)
    assert (await registry.status())["connectors"][0]["status"] == "draining"
    with pytest.raises(PluginRuntimeError, match="^connectorDraining$"):
        async with registry.admit(descriptor):
            pytest.fail("ACK recovery must not restore a drained capability")


@pytest.mark.asyncio
async def test_snapshot_ack_returns_while_the_original_post_commit_settlement_is_pending(application, monkeypatch):  # noqa: F811 - imported pytest fixture
    from tests.agent.test_plugin_contract_schema import snapshot

    registry, _initial = await ready_registry()
    monkeypatch.setattr(api.get_plugin_runtime_composition(), "registry", registry)
    entered, release = asyncio.Event(), asyncio.Event()
    settlements = 0

    async def held_settlement():
        nonlocal settlements
        settlements += 1
        entered.set()
        await release.wait()

    monkeypatch.setattr(api, "settle_existing_scopes", held_settlement)
    payload = snapshot()
    payload["revision"] = 2
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=application),
        base_url="http://127.0.0.1:8199", headers={"Authorization": "Bearer runtime-test"}) as client:
        original = asyncio.create_task(client.put("/plugin-runtime/host-snapshot", json=payload))
        try:
            await asyncio.wait_for(entered.wait(), 3)
            recovered = await asyncio.wait_for(client.post("/plugin-runtime/host-snapshot", json=payload), 3)
            assert recovered.status_code == 200, recovered.text
            assert recovered.json()["revision"] == 2
            assert not original.done()
            assert settlements == 1
        finally:
            release.set()
            await original


@pytest.mark.asyncio
async def test_uncommitted_snapshot_receipt_cannot_refresh_old_idle_or_apply_a_connector(application, monkeypatch):  # noqa: F811 - imported pytest fixture
    from tests.agent.test_plugin_contract_schema import snapshot

    now = [100.0]
    registry, initial = await ready_registry(clock=lambda: now[0])
    monkeypatch.setattr(api.get_plugin_runtime_composition(), "registry", registry)
    original_observations = dict(registry._observations)
    original_entry = registry._attachments[initial.connectors[0].connectorInstanceId]
    now[0] += 31
    payload = snapshot()
    payload["revision"] = 2
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=application),
        base_url="http://127.0.0.1:8199", headers={"Authorization": "Bearer runtime-test"}) as client:
        receipt = await client.post("/plugin-runtime/host-snapshot", json=payload)
    assert receipt.status_code == 409
    assert receipt.json() == {"error": {"category": "snapshotNotAccepted"}}
    assert registry.revision == 1 and registry.expires_at == 130.0
    assert registry._observations == original_observations
    assert registry._attachments[initial.connectors[0].connectorInstanceId] is original_entry
    assert not (await registry.status())["leaseActive"]


@pytest.mark.asyncio
async def test_negative_snapshot_receipt_rejects_the_original_late_put_before_fresh_preparation(application, monkeypatch):  # noqa: F811 - imported pytest fixture
    from tests.agent.test_plugin_contract_schema import snapshot

    now = [100.0]
    registry, _initial = await ready_registry(clock=lambda: now[0])
    monkeypatch.setattr(api.get_plugin_runtime_composition(), "registry", registry)
    entered, release = asyncio.Event(), asyncio.Event()
    original_replace = registry.replace

    async def delayed_replace(value):
        if value.revision == 2:
            entered.set()
            await release.wait()
        return await original_replace(value)

    monkeypatch.setattr(registry, "replace", delayed_replace)
    now[0] += 31
    observations = dict(registry._observations)
    payload = snapshot()
    payload["revision"] = 2
    payload["executionObservations"][0]["sequence"] = 2
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=application),
        base_url="http://127.0.0.1:8199", headers={"Authorization": "Bearer runtime-test"}) as client:
        original = asyncio.create_task(client.put("/plugin-runtime/host-snapshot", json=payload))
        try:
            await asyncio.wait_for(entered.wait(), 3)
            missing = await client.post("/plugin-runtime/host-snapshot", json=payload)
            assert missing.json() == {"error": {"category": "snapshotNotAccepted"}}
            release.set()
            late = await original
            assert late.status_code == 409, "negative receipt must close the late original request"
            assert late.json() == {"error": {"category": "staleRevision"}}
            assert registry.revision == 1 and registry.expires_at == 130.0
            assert registry._observations == observations
            payload["revision"] = 3
            payload["executionObservations"][0].update(sequence=3, state="unknown")
            fresh = await client.put("/plugin-runtime/host-snapshot", json=payload)
            assert fresh.status_code == 200
            assert registry.revision == 3
            assert next(iter(registry._observations.values()))[0].state == "unknown"
        finally:
            release.set()
            await original


@pytest.mark.asyncio
async def test_negative_receipt_is_bounded_and_never_forgets_a_late_other_host_put():
    registry, initial = await ready_registry()
    other = initial.model_copy(update={"hostGeneration": str(uuid4()), "revision": 1})
    with pytest.raises(PluginRuntimeError, match="snapshotNotAccepted"):
        await registry.require_snapshot_receipt(other)
    with pytest.raises(PluginRuntimeError, match="staleRevision"):
        await registry.replace(other)
    for _ in range(127):
        abandoned = initial.model_copy(update={"hostGeneration": str(uuid4()), "revision": 1})
        with pytest.raises(PluginRuntimeError, match="snapshotNotAccepted"):
            await registry.require_snapshot_receipt(abandoned)
    with pytest.raises(PluginRuntimeError, match="snapshotReceiptUnavailable"):
        await registry.require_snapshot_receipt(initial.model_copy(update={"hostGeneration": str(uuid4()), "revision": 1}))
    assert len(registry._abandoned_snapshot_revisions) == 128
    with pytest.raises(PluginRuntimeError, match="staleRevision"):
        await registry.replace(other)
    assert registry.host_generation == initial.hostGeneration and registry.revision == initial.revision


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
async def test_releasing_ordinary_scope_preserves_verification_grant_and_blocks_new_pin():
    registry, initial = await ready_registry()
    value = initial.connectors[0]
    await pin_asset(registry, str(uuid4()), "ordinary-scope")
    request = maintenance(registry, value)
    assert (await registry.begin_maintenance(request)).status == "granted"

    await registry.release_scope("ordinary-scope")
    assert (await registry.preview_with_active_threads(value.identity))[1] == []
    assert (await registry.begin_maintenance(maintenance(registry, value))).status == "busy"
    with pytest.raises(PluginRuntimeError, match="^resourceInMaintenance$"):
        await pin_asset(registry, str(uuid4()), "new-scope")
    async with registry.admit_verification(value, operation_id=request.operationId):
        pass

    completion = MaintenanceCompletionV1(**request.model_dump(), observed="completed")
    assert (await registry.finish_maintenance(completion)).status == "granted"
    await pin_asset(registry, str(uuid4()), "new-scope")
    await registry.release_scope("new-scope")


@pytest.mark.asyncio
@pytest.mark.parametrize("observation_update,replace_error", [
    ({"sequence": 2}, None),
    ({"sequence": 1}, "staleExecutionObservation"),
    ({"sequence": 3, "state": "running"}, None),
    ({"sequence": 3, "state": "unknown"}, None),
    ({"sequence": 3, "ageMilliseconds": 5000}, None),
    ({"sequence": 3, "generation": 2}, "generationChanged"),
], ids=["same-sequence", "older-sequence", "running", "unknown", "expired-idle", "other-generation"])
async def test_failed_verification_keeps_grant_until_fresh_idle_and_no_in_flight_calls(
    observation_update, replace_error,
):
    registry, initial = await ready_registry(clock=lambda: 0.0)
    value = initial.connectors[0]
    baseline = initial.executionObservations[0].model_copy(update={"sequence": 2})
    await registry.replace(initial.model_copy(update={"revision": 2, "executionObservations": [baseline]}))
    request = maintenance(registry, value)
    completion = MaintenanceCompletionV1(**request.model_dump(), observed="compensated")
    assert (await registry.begin_maintenance(request)).status == "granted"
    with pytest.raises(TimeoutError, match="verification result unknown"):
        async with registry.admit_verification(value, operation_id=request.operationId):
            raise TimeoutError("verification result unknown")

    with pytest.raises(PluginRuntimeError, match="^resourceUnverifiable$"):
        await registry.finish_maintenance(completion)
    unsafe = baseline.model_copy(update=observation_update)
    replacement = initial.model_copy(update={"revision": 3, "executionObservations": [unsafe]})
    if replace_error:
        with pytest.raises(PluginRuntimeError, match=f"^{replace_error}$"):
            await registry.replace(replacement)
    else:
        await registry.replace(replacement)
    with pytest.raises(PluginRuntimeError, match="^resourceUnverifiable$"):
        await registry.finish_maintenance(completion)
    assert (await registry.begin_maintenance(maintenance(registry, value))).status == "busy"
    with pytest.raises(PluginRuntimeError, match="^resourceInMaintenance$"):
        await pin_asset(registry, str(uuid4()), "new-scope")

    # A fresh idle observation cannot settle the original operation during a call.
    async with registry.admit_verification(value, operation_id=request.operationId):
        fresh = baseline.model_copy(update={"sequence": 4})
        await registry.replace(initial.model_copy(update={"revision": 4, "executionObservations": [fresh]}))
        with pytest.raises(PluginRuntimeError, match="^resourceBusy$"):
            await registry.finish_maintenance(completion)
    with pytest.raises(PluginRuntimeError, match="^maintenanceOperationMismatch$"):
        await registry.finish_maintenance(completion.model_copy(update={"operationId": str(uuid4())}))
    with pytest.raises(PluginRuntimeError, match="^resourceInMaintenance$"):
        await pin_asset(registry, str(uuid4()), "new-scope")
    assert (await registry.finish_maintenance(completion)).status == "granted"
    await pin_asset(registry, str(uuid4()), "new-scope")
    await registry.release_scope("new-scope")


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
