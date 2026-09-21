import asyncio
from types import SimpleNamespace
from uuid import UUID

import pytest

from app.agent.plugin_runtime.preferences import (
    PluginPreferences,
    PublicPluginPreferenceStoreAdapter,
)
from app.agent.plugin_runtime.registry import PluginRegistry, PluginRuntimeError
from app.agent.plugin_runtime.types import HostSnapshotV1, ToolPreferenceV1

CONNECTOR = "ci_" + "1" * 32
HOST = str(UUID("123e4567-e89b-12d3-a456-426614174000"))


class Store:
    def __init__(self) -> None:
        self.items = {}

    async def get_item(self, namespace, key):
        return self.items.get((tuple(namespace), key))

    async def put_item(self, namespace, key, value, *, index):
        assert index is False
        self.items[(tuple(namespace), key)] = {"value": value}


def snapshot(
    *, revision: int, generation: int, package_id: str = "dlubal-rfem"
) -> HostSnapshotV1:
    return HostSnapshotV1.model_validate(
        {
            "schemaVersion": 1,
            "hostGeneration": HOST,
            "revision": revision,
            "leaseTtlSeconds": 30,
            "connectors": [
                {
                    "connectorInstanceId": CONNECTOR,
                    "packageId": package_id,
                    "pluginVersion": "0.1.0",
                    "artifactVariantId": "windows-x86_64-rfem-test",
                    "providerBuildId": "sha256:" + "2" * 64,
                    "generation": generation,
                    "url": "http://127.0.0.1:8765/mcp",
                    "bearerToken": "test_" + "a" * 40,
                    "toolCatalogDigest": "sha256:" + "3" * 64,
                    "softwareIdentity": "si_" + "4" * 32,
                }
            ],
        }
    )


@pytest.mark.asyncio
async def test_agent_restart_requires_host_reapply_and_preserves_public_preferences():
    store = Store()
    client = SimpleNamespace(store=store)
    first_registry = PluginRegistry()
    initial = snapshot(revision=1, generation=1)
    await first_registry.replace(initial)
    await first_registry.attached(HOST, 1, initial.connectors[0], object())
    assert await first_registry.eligible() == tuple(initial.connectors)

    first_preferences = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(client), asyncio.Lock()
    )
    await first_preferences.update(
        CONNECTOR,
        {"health_check"},
        1,
        [
            ToolPreferenceV1(
                nativeToolName="health_check", enabled=False, approval="block"
            )
        ],
    )

    restarted_registry = PluginRegistry()
    assert await restarted_registry.eligible() == ()
    restarted_preferences = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(client), asyncio.Lock()
    )
    restored = await restarted_preferences.read(CONNECTOR, {"health_check"})
    assert restored.revision == 2
    assert restored.selection("health_check").approval == "block"

    await restarted_registry.replace(initial)
    assert await restarted_registry.eligible() == ()
    await restarted_registry.attached(HOST, 1, initial.connectors[0], object())
    assert await restarted_registry.eligible() == tuple(initial.connectors)


@pytest.mark.asyncio
async def test_lease_expiry_and_rhino_generation_replacement_reject_stale_resume():
    now = [100.0]
    registry = PluginRegistry(clock=lambda: now[0])
    initial = snapshot(revision=1, generation=1, package_id="rhino")
    old = initial.connectors[0]
    await registry.replace(initial)
    await registry.attached(HOST, 1, old, object())

    now[0] = 130.0
    with pytest.raises(PluginRuntimeError, match="leaseExpired"):
        async with registry.admit(old):
            pytest.fail("expired connector admitted")

    now[0] = 131.0
    replacement = snapshot(revision=2, generation=2, package_id="rhino")
    await registry.replace(replacement)
    await registry.attached(HOST, 2, replacement.connectors[0], object())
    assert await registry.eligible() == tuple(replacement.connectors)
    with pytest.raises(PluginRuntimeError, match="generationChanged"):
        await registry.connection(CONNECTOR, generation=old.generation)
    with pytest.raises(PluginRuntimeError, match="generationChanged"):
        async with registry.admit(old):
            pytest.fail("old generation admitted")
