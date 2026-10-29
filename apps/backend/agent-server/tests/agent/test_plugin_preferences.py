import asyncio
from types import SimpleNamespace

import pytest

from app.agent.plugin_runtime.preferences import PublicPluginPreferenceStoreAdapter, PluginPreferences, RHINO_DEFAULT_DISABLED_TOOLS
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


def verified_preview(*, changed=False, extra=False, package="dlubal-rfem", hint=False):
    from app.agent.plugin_runtime.discovery import canonical_digest, normalize_tools
    from app.agent.plugin_runtime.types import (
        InstalledPluginPublicationV1,
        PluginDeclarationV1,
        VerifiedToolPreviewV1,
    )
    from tests.agent.test_plugin_contract_schema import publication

    payload = publication()
    payload["identity"]["packageId"] = package
    payload["configuration"]["packageId"] = package
    payload["configuration"]["secretSlots"][0]["componentId"] = package
    payload["tools"] = [
        {
            "name": "read",
            "inputSchema": {"type": "object"},
            "semanticFingerprint": "sha256:" + ("d" if changed else "c") * 64,
        },
        {
            "name": "write",
            "inputSchema": {"type": "object"},
            "semanticFingerprint": "sha256:" + "e" * 64,
        },
    ]
    if hint:
        payload["tools"][0]["annotations"] = {
            "readOnlyHint": True,
            "destructiveHint": False,
        }
    if changed:
        payload["tools"][0]["inputSchema"] = {
            "type": "object",
            "properties": {"mode": {"type": "string"}},
        }
        payload["tools"][0]["annotations"] = {
            "readOnlyHint": False,
            "destructiveHint": True,
        }
    if extra:
        payload["tools"].append(
            {
                "name": "new",
                "inputSchema": {"type": "object"},
                "semanticFingerprint": "sha256:" + "f" * 64,
            }
        )
    payload["toolCatalogDigest"] = canonical_digest(
        {
            "normalizationVersion": 1,
            "tools": normalize_tools(
                [PluginDeclarationV1.model_validate(tool) for tool in payload["tools"]]
            ),
        }
    )
    return VerifiedToolPreviewV1(InstalledPluginPublicationV1.model_validate(payload))


@pytest.mark.asyncio
async def test_stable_preference_survives_generation_and_unrelated_tool_change():
    from app.agent.plugin_runtime.types import ToolPreferenceV2

    store = Store()
    preferences = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=store)), asyncio.Lock()
    )
    preview = verified_preview()
    identity = preview.publication.identity
    current = await preferences.read(identity, preview)
    change = ToolPreferenceV2(
        nativeToolName="read",
        semanticFingerprint=current.selection("read").semanticFingerprint,
        permission="allow",
    )
    saved = await preferences.update(identity, preview, 1, [change])
    # New resources/generations never participate in stable preference identity.
    from app.agent.plugin_runtime.types import (
        InstalledPluginPublicationV1,
        VerifiedToolPreviewV1,
    )

    refreshed_payload = verified_preview(extra=True).publication.model_dump(
        mode="json", by_alias=True
    )
    refreshed_payload.update(
        pluginVersion="0.2.0", resourceRevision=2, connectorBuildId="sha256:" + "b" * 64
    )
    refreshed = VerifiedToolPreviewV1(
        InstalledPluginPublicationV1.model_validate(refreshed_payload)
    )
    result = await preferences.read(identity, refreshed)
    assert result.selection("read") == saved.selection("read")
    assert result.selection("new").permission == "ask"
    assert list(store.items) == [identity.sourceIdentity + ":" + identity.packageId]


@pytest.mark.asyncio
async def test_changed_semantics_resets_only_changed_tool():
    from app.agent.plugin_runtime.types import ToolPreferenceV2

    preferences = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())),
        asyncio.Lock(),
    )
    preview = verified_preview()
    identity = preview.publication.identity
    initial = await preferences.read(identity, preview)
    saved = await preferences.update(
        identity,
        preview,
        1,
        [
            ToolPreferenceV2(
                nativeToolName=tool.nativeToolName,
                semanticFingerprint=tool.semanticFingerprint,
                permission="disabled",
            )
            for tool in initial.tools
        ],
    )
    result = await preferences.read(identity, verified_preview(changed=True))
    assert result.selection("read").permission == "ask"
    assert result.selection("write") == saved.selection("write")
    assert saved.selection("read").permission == "disabled"  # frozen prior result


@pytest.mark.asyncio
async def test_hint_does_not_grant_allow_and_legacy_record_is_never_migrated():
    store = Store()
    store.items[CID] = {"value": PreferenceSnapshotForTest()}
    preferences = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=store)), asyncio.Lock()
    )
    preview = verified_preview(hint=True)
    result = await preferences.read(preview.publication.identity, preview)
    assert result.selection("read").permission == "ask"
    assert result.revision == 1


def PreferenceSnapshotForTest():
    return {
        "schemaVersion": 1,
        "revision": 99,
        "tools": [
            {"nativeToolName": "read", "enabled": True, "approval": "always_allow"}
        ],
    }


@pytest.mark.asyncio
async def test_stable_cas_and_fingerprint_changes_are_atomic():
    from app.agent.plugin_runtime.types import ToolPreferenceV2

    preferences = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())),
        asyncio.Lock(),
    )
    preview = verified_preview()
    identity = preview.publication.identity
    good = ToolPreferenceV2(
        nativeToolName="read",
        semanticFingerprint="sha256:" + "c" * 64,
        permission="disabled",
    )
    bad = ToolPreferenceV2(
        nativeToolName="write",
        semanticFingerprint="sha256:" + "0" * 64,
        permission="allow",
    )
    with pytest.raises(PluginRuntimeError, match="semanticFingerprintMismatch"):
        await preferences.update(identity, preview, 1, [good, bad])
    assert (await preferences.read(identity, preview)).selection(
        "read"
    ).permission == "ask"
    results = await asyncio.gather(
        *(preferences.update(identity, preview, 1, [good]) for _ in range(2)),
        return_exceptions=True
    )
    assert (
        sum(
            isinstance(result, PluginRuntimeError)
            and result.category == "preferenceConflict"
            for result in results
        )
        == 1
    )
    assert (await preferences.read(identity, preview)).revision == 2


@pytest.mark.asyncio
async def test_uncertain_write_requires_readback_without_retry():
    from app.agent.plugin_runtime.types import ToolPreferenceV2

    class UncertainStore(Store):
        writes = 0

        async def put_item(self, *args, **kwargs):
            self.writes += 1
            await super().put_item(*args, **kwargs)
            raise RuntimeError("PRIVATE-MARKER")

    store = UncertainStore()
    preferences = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=store)), asyncio.Lock()
    )
    preview = verified_preview()
    identity = preview.publication.identity
    change = ToolPreferenceV2(
        nativeToolName="read",
        semanticFingerprint="sha256:" + "c" * 64,
        permission="allow",
    )
    with pytest.raises(PluginRuntimeError, match="preferencesUnavailable"):
        await preferences.update(identity, preview, 1, [change])
    assert store.writes == 1
    observed = await preferences.read(identity, preview)
    assert observed.revision == 2 and observed.selection("read").permission == "allow"


def test_verified_preview_is_immutable_even_through_nested_schema():
    preview = verified_preview()
    original = preview.publication.tools[0].input_schema.copy()
    preview.publication.tools[0].input_schema["PRIVATE-MARKER"] = True
    assert preview.publication.tools[0].input_schema == original


@pytest.mark.asyncio
async def test_removed_tools_omitted_and_rhino_dangerous_defaults_disabled():
    from app.agent.plugin_runtime.discovery import canonical_digest, normalize_tools
    from app.agent.plugin_runtime.types import (
        InstalledPluginPublicationV1,
        PluginDeclarationV1,
        VerifiedToolPreviewV1,
    )

    preferences = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())),
        asyncio.Lock(),
    )
    payload = verified_preview(package="rhino").publication.model_dump(
        mode="json", by_alias=True
    )
    payload["tools"] = [
        {
            "name": name,
            "inputSchema": {"type": "object"},
            "semanticFingerprint": "sha256:" + "c" * 64,
        }
        for name in RHINO_DEFAULT_DISABLED_TOOLS
    ]
    payload["toolCatalogDigest"] = canonical_digest(
        {
            "normalizationVersion": 1,
            "tools": normalize_tools(
                [PluginDeclarationV1.model_validate(tool) for tool in payload["tools"]]
            ),
        }
    )
    preview = VerifiedToolPreviewV1(
        InstalledPluginPublicationV1.model_validate(payload)
    )
    initial = await preferences.read(preview.publication.identity, preview)
    assert {tool.permission for tool in initial.tools} == {"disabled"}
    payload["tools"] = []
    payload["toolCatalogDigest"] = canonical_digest(
        {"normalizationVersion": 1, "tools": []}
    )
    removed = VerifiedToolPreviewV1(
        InstalledPluginPublicationV1.model_validate(payload)
    )
    assert (await preferences.read(removed.publication.identity, removed)).tools == []
    assert len(initial.tools) == 3


@pytest.mark.asyncio
async def test_readback_mismatch_is_not_reported_as_saved():
    from app.agent.plugin_runtime.types import ToolPreferenceV2

    class LostWriteStore(Store):
        async def put_item(self, *args, **kwargs):
            pass

    prefs = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=LostWriteStore())),
        asyncio.Lock(),
    )
    preview = verified_preview()
    change = ToolPreferenceV2(
        nativeToolName="read",
        semanticFingerprint="sha256:" + "c" * 64,
        permission="allow",
    )
    with pytest.raises(PluginRuntimeError, match="preferencesUnavailable"):
        await prefs.update(preview.publication.identity, preview, 1, [change])


@pytest.mark.asyncio
@pytest.mark.parametrize("native", ["读取模型", "model.inspect!", "inspect_" + "x" * 180])
async def test_v2_raw_mcp_name_preview_preferences_and_frozen_wrapper(native):
    from contextlib import asynccontextmanager
    from fastmcp import Client, FastMCP
    from app.agent.plugin_runtime.discovery import canonical_digest, normalize_tools, discover_connector
    from app.agent.plugin_runtime.execution_gate import wrap_plugin_tool
    from app.agent.plugin_runtime.types import InstalledPluginPublicationV1, VerifiedToolPreviewV1
    from tests.agent.test_plugin_contract_schema import publication
    from tests.agent.test_plugin_discovery import v2_descriptor

    server = FastMCP("raw-native-name")
    calls = []

    @server.tool(name=native)
    def inspect() -> str:
        """Inspect fixture only."""
        calls.append(native)
        return "observed"

    async with Client(server) as client:
        declarations = normalize_tools(await client.list_tools())
    digest = canonical_digest({"normalizationVersion": 1, "tools": declarations})
    preview = VerifiedToolPreviewV1(InstalledPluginPublicationV1.model_validate({
        **publication(), "toolCatalogDigest": digest,
        "tools": [{**tool, "semanticFingerprint": "sha256:" + "a" * 64} for tool in declarations],
    }))
    prefs = PluginPreferences(PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())), asyncio.Lock())
    initial = await prefs.read(preview.publication.identity, preview)
    choice = initial.selection(native).model_copy(update={"permission": "allow"})
    saved = await prefs.update(preview.publication.identity, preview, 1, [choice])
    assert (await prefs.read(preview.publication.identity, preview)).selection(native) == choice
    with pytest.raises(PluginRuntimeError, match="unknownTool"):
        await prefs.update(preview.publication.identity, preview, saved.revision,
            [type(choice)(nativeToolName="未签名!", permission="allow", semanticFingerprint=choice.semanticFingerprint)])
    with pytest.raises(PluginRuntimeError, match="semanticFingerprintMismatch"):
        await prefs.update(preview.publication.identity, preview, saved.revision,
            [type(choice)(nativeToolName=native, permission="allow", semanticFingerprint="sha256:" + "0" * 64)])
    assert (await prefs.read(preview.publication.identity, preview)).revision == saved.revision

    class Admission:
        @asynccontextmanager
        async def admit_scope(self, descriptor, *, scope_ref):
            assert scope_ref == "fixture-scope"
            yield

    descriptor = v2_descriptor(toolCatalogDigest=digest)
    async with discover_connector(descriptor, expected_digest=digest, client_factory=lambda _: Client(server)) as discovered:
        wrapped = wrap_plugin_tool(discovered.catalog.tools[0], descriptor=descriptor, native_name=native,
            frozen_selection=saved.selection(native), scope_ref="fixture-scope", registry=Admission())
        assert len(wrapped.name) <= 64 and wrapped.name.isascii()
        assert "observed" in str(await wrapped.ainvoke({}))
    assert calls == [native]
    with pytest.raises(ValueError):
        ToolPreferenceV1(nativeToolName=native, enabled=True, approval="ask")
