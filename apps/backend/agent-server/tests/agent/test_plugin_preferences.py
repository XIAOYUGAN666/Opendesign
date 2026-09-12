import asyncio
from types import SimpleNamespace

import pytest

from app.agent.plugin_runtime.preferences import PublicPluginPreferenceStoreAdapter, PluginPreferences
from app.agent.plugin_runtime.registry import PluginRuntimeError
from app.agent.plugin_runtime.types import ToolPreferenceV1

CID = "ci_" + "1" * 32


class Store:
    def __init__(self):
        self.items = {}

    async def get_item(self, namespace, key):
        assert tuple(namespace) == ("plugin-runtime", "tool-preferences")
        return self.items.get(key)

    async def put_item(self, namespace, key, value, *, index):
        assert tuple(namespace) == ("plugin-runtime", "tool-preferences")
        assert index is False
        self.items[key] = {"value": value}


@pytest.mark.asyncio
async def test_default_all_enabled_revision_conflicts_and_native_addressing():
    store = Store()
    preferences = PluginPreferences(PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=store)), asyncio.Lock())
    initial = await preferences.read(CID, {"read", "write"})
    assert initial.revision == 1
    assert all(item.enabled and item.approval == "ask" for item in initial.tools)
    update = ToolPreferenceV1(nativeToolName="write", enabled=False, approval="always_allow")
    changed = await preferences.update(CID, {"read", "write"}, 1, [update])
    assert changed.revision == 2
    assert changed.selection("read").enabled
    assert changed.selection("write").approval == "always_allow"
    assert not changed.selection("write").enabled
    with pytest.raises(PluginRuntimeError, match="preferenceConflict"):
        await preferences.update(CID, {"read", "write"}, 1, [update])
    with pytest.raises(PluginRuntimeError, match="unknownTool"):
        await preferences.update(CID, {"read"}, 2, [update])
    assert (await preferences.read("ci_" + "2" * 32, {"write"})).selection("write").enabled


@pytest.mark.asyncio
async def test_malformed_store_is_not_replaced_with_default_authority():
    store = Store()
    store.items[CID] = {"value": {"revision": 100, "allEnabled": True}}
    preferences = PluginPreferences(PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=store)), asyncio.Lock())
    with pytest.raises(PluginRuntimeError, match="preferencesUnavailable"):
        await preferences.read(CID, {"write"})
