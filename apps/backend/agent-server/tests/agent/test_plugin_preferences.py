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


@pytest.mark.asyncio
async def test_rhino_high_risk_defaults_are_package_and_catalog_scoped():
    store = Store()
    preferences = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=store)), asyncio.Lock()
    )
    names = {
        "run_command",
        "execute_rhinoscript_python_code",
        "execute_rhinocommon_csharp_code",
        "inspect_document",
    }
    digest = "sha256:" + "a" * 64
    initial = await preferences.read(
        CID,
        names,
        package_id="rhino",
        generation=1,
        tool_catalog_digest=digest,
    )
    disabled = {item.nativeToolName for item in initial.tools if not item.enabled}
    assert disabled == {
        "run_command",
        "execute_rhinoscript_python_code",
        "execute_rhinocommon_csharp_code",
    }
    assert all(item.approval == "ask" for item in initial.tools)

    saved = await preferences.update(
        CID,
        names,
        initial.revision,
        [
            ToolPreferenceV1(
                nativeToolName="run_command", enabled=True, approval="ask"
            )
        ],
        package_id="rhino",
        generation=1,
        tool_catalog_digest=digest,
    )
    assert saved.selection("run_command").enabled
    assert saved.selection("run_command").approval == "ask"

    other_package = await preferences.read(
        "ci_" + "2" * 32,
        names,
        package_id="dlubal-rfem",
        generation=1,
        tool_catalog_digest=digest,
    )
    assert all(item.enabled and item.approval == "ask" for item in other_package.tools)

    changed_catalog = await preferences.read(
        CID,
        names | {"new_native_tool"},
        package_id="rhino",
        generation=2,
        tool_catalog_digest="sha256:" + "b" * 64,
    )
    assert not changed_catalog.selection("run_command").enabled
    assert changed_catalog.selection("new_native_tool").enabled
    assert {item.nativeToolName for item in changed_catalog.tools if not item.enabled} == {
        "run_command",
        "execute_rhinoscript_python_code",
        "execute_rhinocommon_csharp_code",
    }
