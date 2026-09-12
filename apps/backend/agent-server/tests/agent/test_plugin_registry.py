from uuid import uuid4

import pytest

from app.agent.plugin_runtime.registry import PluginRegistry, PluginRuntimeError
from app.agent.plugin_runtime.types import HostSnapshotV1


def snapshot(*, host=None, revision=1, generation=1, connectors=True):
    return HostSnapshotV1.model_validate({
        "schemaVersion": 1, "hostGeneration": host or str(uuid4()), "revision": revision,
        "leaseTtlSeconds": 30, "connectors": [{
            "connectorInstanceId": "ci_" + "1" * 32, "packageId": "dlubal-rfem",
            "pluginVersion": "0.1.0", "artifactVariantId": "windows-x86_64-rfem-test",
            "providerBuildId": "sha256:" + "2" * 64, "generation": generation,
            "url": "http://127.0.0.1:8765/mcp", "bearerToken": "test_" + "a" * 40,
            "toolCatalogDigest": "sha256:" + "3" * 64,
            "softwareIdentity": "si_" + "4" * 32,
        }] if connectors else [],
    })


@pytest.mark.asyncio
async def test_lease_revision_generation_and_drain_are_admission_boundaries():
    now = [100.0]
    registry = PluginRegistry(clock=lambda: now[0])
    initial = snapshot()
    await registry.replace(initial)
    connector = initial.connectors[0]
    with pytest.raises(PluginRuntimeError, match="connectorUnavailable"):
        async with registry.admit(connector):
            pytest.fail("unverified attachment admitted")
    await registry.attached(initial.hostGeneration, 1, connector, object())
    async with registry.admit(connector):
        assert await registry.drain(connector.connectorInstanceId, 1) == 1
        with pytest.raises(PluginRuntimeError, match="connectorDraining"):
            async with registry.admit(connector):
                pytest.fail("drained connector admitted")
    assert (await registry.status())["connectors"][0]["inFlight"] == 0
    with pytest.raises(PluginRuntimeError, match="generationChanged"):
        await registry.replace(snapshot(host=initial.hostGeneration, revision=2))
    with pytest.raises(PluginRuntimeError, match="staleRevision"):
        await registry.replace(initial)
    await registry.replace(snapshot(host=initial.hostGeneration, revision=2, generation=2))
    with pytest.raises(PluginRuntimeError, match="generationChanged"):
        async with registry.admit(connector):
            pytest.fail("old run admitted")
    await registry.renew(initial.hostGeneration, 2)
    now[0] += 30
    with pytest.raises(PluginRuntimeError, match="leaseExpired"):
        await registry.renew(initial.hostGeneration, 2)


@pytest.mark.asyncio
async def test_new_host_revokes_old_host_and_late_discovery():
    registry = PluginRegistry()
    old = snapshot()
    await registry.replace(old)
    new = snapshot(generation=2)
    await registry.replace(new)
    assert not await registry.attached(old.hostGeneration, 1, old.connectors[0], object())
    with pytest.raises(PluginRuntimeError, match="hostRevoked"):
        await registry.replace(snapshot(host=old.hostGeneration, revision=2, generation=3))
    with pytest.raises(PluginRuntimeError, match="staleRevision"):
        await registry.renew(old.hostGeneration, 1)


@pytest.mark.asyncio
async def test_inflight_finishes_as_unknown_after_revocation():
    registry = PluginRegistry()
    initial = snapshot()
    await registry.replace(initial)
    descriptor = initial.connectors[0]
    await registry.attached(initial.hostGeneration, 1, descriptor, object())
    with pytest.raises(PluginRuntimeError, match="resultUnknown"):
        async with registry.admit(descriptor):
            await registry.replace(snapshot(host=initial.hostGeneration, revision=2, connectors=False))


@pytest.mark.asyncio
async def test_same_generation_cannot_change_authenticated_identity():
    registry = PluginRegistry()
    initial = snapshot()
    await registry.replace(initial)
    changed = initial.model_dump()
    changed["revision"] = 2
    changed["connectors"][0]["bearerToken"] = "different_" + "b" * 40
    with pytest.raises(PluginRuntimeError, match="generationChanged"):
        await registry.replace(HostSnapshotV1.model_validate(changed))
