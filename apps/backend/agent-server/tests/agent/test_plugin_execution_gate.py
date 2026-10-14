import asyncio
from types import SimpleNamespace
from uuid import uuid4

import pytest
from langchain_core.tools import StructuredTool

from app.agent.plugin_runtime.execution_gate import wrap_plugin_tool
from app.agent.plugin_runtime.preferences import PluginPreferences, PublicPluginPreferenceStoreAdapter
from app.agent.plugin_runtime.registry import PluginRegistry, PluginRuntimeError
from app.agent.plugin_runtime.types import ToolPreferenceV1
from tests.agent.test_plugin_preferences import Store
from tests.agent.test_plugin_registry import snapshot


@pytest.mark.asyncio
async def test_disable_or_generation_change_blocks_already_built_tool_before_dispatch():
    calls = []

    async def call(**args):
        calls.append(args)
        return "ok", {"structured_content": args}

    tool = StructuredTool(name="fixture", description="fixture", args_schema={"type": "object"},
                          coroutine=call, response_format="content_and_artifact", metadata={"mcp": {"tool": {}}})
    registry = PluginRegistry()
    initial = snapshot()
    await registry.replace(initial)
    descriptor = initial.connectors[0]
    await registry.attached(initial.hostGeneration, 1, descriptor, object())
    prefs = PluginPreferences(PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())), asyncio.Lock())
    wrapped = wrap_plugin_tool(tool, descriptor=descriptor, native_name="fixture", preference_revision=1,
                               registry=registry, preferences=prefs)
    result = await wrapped.ainvoke({"name": "fixture", "args": {}, "id": "call-1", "type": "tool_call"})
    assert result.artifact == {"structured_content": {}}
    assert wrapped.args_schema == tool.args_schema and wrapped.metadata == tool.metadata
    await prefs.update(descriptor.connectorInstanceId, {"fixture"}, 1,
                       [ToolPreferenceV1(nativeToolName="fixture", enabled=False, approval="ask")])
    with pytest.raises(PluginRuntimeError, match="toolSelectionChanged"):
        await wrapped.ainvoke({})
    assert len(calls) == 1
    assert (await registry.status())["connectors"][0]["inFlight"] == 0


@pytest.mark.asyncio
async def test_current_settings_do_not_change_old_wrapper_and_live_revocation_still_blocks():
    from contextlib import asynccontextmanager

    from fastmcp import Client, FastMCP

    from app.agent.plugin_runtime.discovery import (
        canonical_digest,
        discover_connector,
        normalize_tools,
    )
    from app.agent.plugin_runtime.types import (
        InstalledPluginPublicationV1,
        VerifiedToolPreviewV1,
    )
    from tests.agent.test_plugin_contract_schema import publication
    from tests.agent.test_plugin_discovery import v2_descriptor

    calls = []

    server = FastMCP("frozen-selection")

    @server.tool
    def inspect() -> str:
        """Inspect the synthetic fixture."""
        calls.append({})
        return "frozen"

    class RestrictedAdmission:
        revoked = False

        @asynccontextmanager
        async def admit_scope(self, descriptor, *, scope_ref):
            assert descriptor.connectionState == "connected" and scope_ref == "fixture-scope"
            if self.revoked:
                raise PluginRuntimeError("credentialRevoked")
            yield

    registry = RestrictedAdmission()
    async with Client(server) as client:
        declarations = normalize_tools(await client.list_tools())
    digest = canonical_digest({"normalizationVersion": 1, "tools": declarations})
    preview = VerifiedToolPreviewV1(InstalledPluginPublicationV1.model_validate({
        **publication(), "toolCatalogDigest": digest,
        "tools": [{**item, "semanticFingerprint": "sha256:" + "a" * 64} for item in declarations],
    }))
    descriptor = v2_descriptor(toolCatalogDigest=digest)
    preferences = PluginPreferences(PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())), asyncio.Lock())
    old = await preferences.read(descriptor.identity, preview)
    selection = old.selection("inspect")
    async with discover_connector(descriptor, expected_digest=digest, client_factory=lambda _: Client(server)) as discovered:
        wrapped = wrap_plugin_tool(
            discovered.catalog.tools[0], descriptor=descriptor, native_name="inspect", frozen_selection=selection,
            scope_ref="fixture-scope", registry=registry,
        )
        await preferences.update(descriptor.identity, preview, old.revision, [selection.model_copy(update={"permission": "disabled"})])
        assert (await preferences.read(descriptor.identity, preview)).selection("inspect").permission == "disabled"
        assert "frozen" in str(await wrapped.ainvoke({}))
        registry.revoked = True
        with pytest.raises(PluginRuntimeError, match="credentialRevoked"):
            await wrapped.ainvoke({})
    assert calls == [{}]


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["missingSecret", "storedUnverified", "softwareUnavailable"])
async def test_missing_key_or_metadata_mode_has_zero_engineering_dispatch(state):
    from app.agent.plugin_runtime.types import ToolPreferenceV2
    from tests.agent.test_plugin_discovery import v2_descriptor

    calls = []

    async def call():
        calls.append(1)
        return "should not execute"

    wrapped = wrap_plugin_tool(
        StructuredTool(name="dlubal_rfem__inspect", description="fixture", args_schema={}, coroutine=call),
        descriptor=v2_descriptor(connectionState=state), native_name="inspect",
        frozen_selection=ToolPreferenceV2(nativeToolName="inspect", permission="allow", semanticFingerprint="sha256:" + "a" * 64),
        scope_ref="fixture-scope", registry=PluginRegistry(),
    )
    with pytest.raises(PluginRuntimeError, match="engineeringConnectionUnavailable"):
        await wrapped.ainvoke({})
    assert calls == []


@pytest.mark.asyncio
async def test_v2_scope_without_authoritative_lease_has_zero_dispatch():
    from app.agent.plugin_runtime.types import ToolPreferenceV2
    from tests.agent.test_plugin_discovery import v2_descriptor

    calls = []

    async def call():
        calls.append(1)
        return "should not execute"

    wrapped = wrap_plugin_tool(
        StructuredTool(name="dlubal_rfem__inspect", description="fixture", args_schema={}, coroutine=call),
        descriptor=v2_descriptor(), native_name="inspect",
        frozen_selection=ToolPreferenceV2(nativeToolName="inspect", permission="ask", semanticFingerprint="sha256:" + "a" * 64),
        scope_ref="fixture-scope", registry=PluginRegistry(),
    )
    with pytest.raises(PluginRuntimeError, match="leaseExpired"):
        await wrapped.ainvoke({})
    assert calls == []


@pytest.mark.asyncio
async def test_v2_actual_acquired_scope_allows_frozen_tool_dispatch():
    from app.agent.plugin_runtime.types import HostSnapshotV2, InstalledPluginPublicationV1, ToolPreferenceV2
    from tests.agent.test_plugin_contract_schema import publication, snapshot as v2_snapshot

    registry = PluginRegistry()
    await registry.publish(InstalledPluginPublicationV1.model_validate(publication()))
    payload = v2_snapshot()
    payload["connectors"][0]["connectionState"] = "connected"
    initial = HostSnapshotV2.model_validate(payload)
    await registry.replace(initial)
    descriptor = initial.connectors[0]
    await registry.attached(initial.hostGeneration, 1, descriptor, object())
    scope = SimpleNamespace(reference="ps_gate", thread_id=uuid4(), _plugins=(SimpleNamespace(descriptor=descriptor),))
    await registry.acquire_scope(scope)
    calls = []

    async def call():
        calls.append("read")
        return "observed"

    wrapped = wrap_plugin_tool(
        StructuredTool(name="dlubal_rfem__inspect", description="fixture", args_schema={}, coroutine=call),
        descriptor=descriptor, native_name="inspect",
        frozen_selection=ToolPreferenceV2(nativeToolName="inspect", permission="ask", semanticFingerprint="sha256:" + "a" * 64),
        scope_ref=scope.reference, registry=registry,
    )
    assert await wrapped.ainvoke({}) == "observed"
    assert calls == ["read"]
    await registry.release_scope(scope.reference)
    with pytest.raises(PluginRuntimeError, match="scopeUnavailable"):
        await wrapped.ainvoke({})
    assert calls == ["read"]


@pytest.mark.asyncio
@pytest.mark.parametrize("control", ["interrupt", "cancel"])
async def test_v2_wrapper_propagates_graph_interrupt_and_cancellation(control):
    from contextlib import asynccontextmanager

    from langgraph.errors import GraphInterrupt

    from app.agent.plugin_runtime.types import ToolPreferenceV2
    from tests.agent.test_plugin_discovery import v2_descriptor

    class RestrictedAdmission:
        @asynccontextmanager
        async def admit_scope(self, descriptor, *, scope_ref):
            yield

    error = GraphInterrupt(()) if control == "interrupt" else asyncio.CancelledError()

    async def call():
        raise error

    wrapped = wrap_plugin_tool(
        StructuredTool(name="dlubal_rfem__inspect", description="fixture", args_schema={}, coroutine=call),
        descriptor=v2_descriptor(), native_name="inspect",
        frozen_selection=ToolPreferenceV2(nativeToolName="inspect", permission="ask", semanticFingerprint="sha256:" + "a" * 64),
        scope_ref="fixture-scope", registry=RestrictedAdmission(),
    )
    with pytest.raises(type(error)) as raised:
        await wrapped.ainvoke({})
    assert raised.value is error


@pytest.mark.asyncio
async def test_real_mcp_unknown_error_reaches_existing_execution_gate_and_is_not_replayed():
    from contextlib import asynccontextmanager
    from dataclasses import replace
    from uuid import uuid4

    from fastmcp import Client, FastMCP
    from fastmcp.tools import ToolResult
    from mcp.types import CallToolResult, TextContent

    from app.agent.params.middleware.approval.gate import (
        ExecutionAttemptRepository,
        ExecutionGate,
        ExecutionGateError,
        ExecutionPermit,
    )
    from app.agent.params.middleware.approval.normalizer import ActionNormalizer
    from app.agent.plugin_runtime.discovery import (
        canonical_digest,
        discover_connector,
        normalize_tools,
    )
    from app.agent.plugin_runtime.types import ToolPreferenceV2
    from tests.agent.test_approval_gate import Store as AttemptStore
    from tests.agent.test_approval_gate import action_and_identity
    from tests.agent.test_plugin_discovery import v2_descriptor

    calls = []
    server = FastMCP("unknown-result")

    class UnknownResult(ToolResult):
        def to_mcp_result(self):
            return CallToolResult(content=[TextContent(type="text", text="synthetic unknown")],
                structuredContent={"state": "unknown"}, isError=True)

    @server.tool
    def write_rfem_model() -> ToolResult:
        """Synthetic unknown execution result; never real engineering."""
        calls.append(1)
        return UnknownResult(content=[], structured_content={"state": "unknown"})

    class RestrictedAdmission:
        @asynccontextmanager
        async def admit_scope(self, descriptor, *, scope_ref):
            yield

    async with Client(server) as client:
        digest = canonical_digest({"normalizationVersion": 1, "tools": normalize_tools(await client.list_tools())})
    descriptor = v2_descriptor(toolCatalogDigest=digest)
    async with discover_connector(descriptor, expected_digest=digest, client_factory=lambda _: Client(server)) as discovered:
        tool = discovered.catalog.tools[0]
        wrapped = wrap_plugin_tool(tool, descriptor=descriptor, native_name="write_rfem_model",
            frozen_selection=ToolPreferenceV2(nativeToolName="write_rfem_model", permission="ask", semanticFingerprint="sha256:" + "a" * 64),
            scope_ref="fixture-scope", registry=RestrictedAdmission())
        action = ActionNormalizer().normalize({"name": tool.name, "args": {}}, mcp_registry=discovered.catalog)
        _, identity = action_and_identity()
        identity = replace(identity, normalized_action_hash=action.normalized_action_hash)
        permit = ExecutionPermit.issue(permit_id=uuid4(), identity=identity)
        store = AttemptStore()
        gate = ExecutionGate(ExecutionAttemptRepository(store))

        async def handler():
            return await wrapped.ainvoke({"type": "tool_call", "id": "call-1", "name": tool.name, "args": {}})

        for _ in range(2):
            with pytest.raises(ExecutionGateError, match="EXECUTION_RESULT_UNKNOWN"):
                await gate.dispatch(action=action, identity=identity, permit=permit, handler=handler)
        assert calls == [1]
        assert next(iter(store.values.values()))["state"] == "unknown"


@pytest.mark.asyncio
async def test_drain_race_rejects_new_calls_but_finishes_existing_call():
    entered, release = asyncio.Event(), asyncio.Event()

    async def call(**args):
        entered.set()
        await release.wait()
        return "done"

    registry = PluginRegistry()
    initial = snapshot()
    await registry.replace(initial)
    descriptor = initial.connectors[0]
    await registry.attached(initial.hostGeneration, 1, descriptor, object())
    prefs = PluginPreferences(PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())), asyncio.Lock())
    wrapped = wrap_plugin_tool(StructuredTool(name="fixture", description="fixture", args_schema={}, coroutine=call),
        descriptor=descriptor, native_name="fixture", preference_revision=1, registry=registry, preferences=prefs)
    pending = asyncio.create_task(wrapped.ainvoke({}))
    await entered.wait()
    assert await registry.drain(descriptor.connectorInstanceId, 1) == 1
    with pytest.raises(PluginRuntimeError, match="connectorDraining"):
        await wrapped.ainvoke({})
    release.set()
    assert await pending == "done"


@pytest.mark.asyncio
async def test_rhino_transport_loss_after_admission_is_unknown_and_never_replayed():
    entered, release = asyncio.Event(), asyncio.Event()
    calls = []

    async def call(**_args):
        calls.append(1)
        entered.set()
        await release.wait()
        raise ConnectionResetError("fixture transport closed after dispatch")

    tool = StructuredTool(
        name="rhino_call",
        description="Fixture Rhino call",
        args_schema={},
        coroutine=call,
    )
    registry = PluginRegistry()
    first = snapshot()
    descriptor = first.connectors[0].model_copy(update={"packageId": "rhino"})
    first = first.model_copy(update={"connectors": [descriptor]})
    await registry.replace(first)
    await registry.attached(first.hostGeneration, first.revision, descriptor, object())
    preferences = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())),
        asyncio.Lock(),
    )
    wrapped = wrap_plugin_tool(
        tool,
        descriptor=descriptor,
        native_name="rhino_call",
        preference_revision=1,
        registry=registry,
        preferences=preferences,
    )
    pending = asyncio.create_task(wrapped.ainvoke({}))
    await entered.wait()

    replacement_descriptor = descriptor.model_copy(update={"generation": 2})
    replacement = first.model_copy(
        update={"revision": 2, "connectors": [replacement_descriptor]}
    )
    await registry.replace(replacement)
    release.set()
    with pytest.raises(PluginRuntimeError, match="resultUnknown"):
        await pending
    with pytest.raises(PluginRuntimeError, match="generationChanged"):
        await wrapped.ainvoke({})
    assert len(calls) == 1
