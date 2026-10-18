import asyncio
from dataclasses import replace
from types import SimpleNamespace

import pytest
from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware
from app.agent.plugin_runtime.catalog import PluginToolCatalog
from app.agent.plugin_runtime.discovery import discover_connector
from app.agent.plugin_runtime.execution_gate import wrap_plugin_tool
from app.agent.plugin_runtime.preferences import (
    PluginPreferences,
    PublicPluginPreferenceStoreAdapter,
)
from app.agent.plugin_runtime.registry import PluginRegistry
from app.agent.plugin_runtime.types import ToolPreferenceV1
from app.agent.run_context import EffectiveRunContext
from fastmcp import Client, FastMCP
from langchain_core.messages import HumanMessage
from tests.agent.test_approval_middleware import (
    ModelRequest,
    Runtime,
    ToolRequest,
    effective,
    model_handler,
)
from tests.agent.test_approval_middleware import Store as ApprovalStore
from tests.agent.test_plugin_preferences import Store
from tests.agent.test_plugin_registry import snapshot


@pytest.mark.asyncio
async def test_required_or_rejected_approval_has_zero_plugin_admissions_and_requests(
    monkeypatch,
):
    import langchain.agents.middleware.human_in_the_loop as approval_module

    server = FastMCP("approval")
    calls = []

    @server.tool(annotations={"readOnlyHint": False, "destructiveHint": True})
    def run_command(value: int) -> dict:
        calls.append(value)
        return {"value": value}

    registry = PluginRegistry()
    initial = snapshot()
    descriptor = initial.connectors[0].model_copy(update={"packageId": "rhino"})
    initial = initial.model_copy(update={"connectors": [descriptor]})
    await registry.replace(initial)
    async with discover_connector(
        descriptor, expected_digest=None, client_factory=lambda _: Client(server)
    ) as discovered:
        await registry.attached(initial.hostGeneration, 1, descriptor, discovered)
        entry = next(iter(discovered.catalog.tools_by_adapter_name.values()))
        preferences = PluginPreferences(
            PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())),
            asyncio.Lock(),
        )
        initial_preferences = await preferences.read(
            descriptor.connectorInstanceId,
            {"run_command"},
            package_id="rhino",
            generation=descriptor.generation,
            tool_catalog_digest=descriptor.toolCatalogDigest,
        )
        assert not initial_preferences.selection("run_command").enabled
        enabled_preferences = await preferences.update(
            descriptor.connectorInstanceId,
            {"run_command"},
            initial_preferences.revision,
            [
                ToolPreferenceV1(
                    nativeToolName="run_command", enabled=True, approval="ask"
                )
            ],
            package_id="rhino",
            generation=descriptor.generation,
            tool_catalog_digest=descriptor.toolCatalogDigest,
        )
        assert enabled_preferences.selection("run_command").enabled
        assert enabled_preferences.selection("run_command").approval == "ask"
        wrapped = wrap_plugin_tool(
            entry.tool,
            descriptor=descriptor,
            native_name="run_command",
            preference_revision=enabled_preferences.revision,
            registry=registry,
            preferences=preferences,
        )
        catalog = PluginToolCatalog(
            {entry.adapter_tool_name: replace(entry, tool=wrapped)}
        )
        middleware = ApprovalPolicyMiddleware(registry_service=catalog)
        call = {
            "id": "plugin-call",
            "name": entry.adapter_tool_name,
            "args": {"value": 1},
        }
        runtime = Runtime(ApprovalStore())
        state = {
            "messages": [HumanMessage(content="mutate the fixture")],
            "effective_run_context": effective(),
        }
        response = await middleware.awrap_model_call(
            ModelRequest(state=state, runtime=runtime, tools=[wrapped]),
            lambda _: model_handler(call),
        )
        pending = {
            **state,
            **response.command.update,
            "messages": response.model_response.result,
        }

        async def handler(request):
            return await wrapped.ainvoke({**request.tool_call, "type": "tool_call"})

        denied = await middleware.awrap_tool_call(
            ToolRequest(pending, runtime, call), handler
        )
        assert denied.status == "error"
        assert calls == []
        assert (await registry.status())["connectors"][0]["inFlight"] == 0
        monkeypatch.setattr(
            approval_module,
            "interrupt",
            lambda _: {
                "decisions": [{"type": "reject"}],
            },
        )
        decision = await middleware.aafter_model(pending, runtime)
        rejected = await middleware.awrap_tool_call(
            ToolRequest({**pending, **decision}, runtime, call), handler
        )
        assert rejected.status == "error" and calls == []


def frozen_fixture(monkeypatch):
    """Real frozen authority, synthetic callable; no engineering software."""
    from contextlib import AsyncExitStack
    from uuid import UUID, uuid4
    from langchain_core.tools import StructuredTool
    from app.agent.plugin_runtime import run_scope
    from app.agent.plugin_runtime.catalog import PluginToolEntry, stable_tool_name
    from app.agent.plugin_runtime.preferences import StablePreferenceSnapshot
    from app.agent.plugin_runtime.types import InstalledPluginPublicationV1, VerifiedToolPreviewV1, ToolPreferenceV2
    from app.agent.params.middleware.approval.types import ToolIdentity
    from tests.agent.test_plugin_contract_schema import publication

    preview = VerifiedToolPreviewV1(InstalledPluginPublicationV1.model_validate(publication()))
    native = preview.publication.tools[0].name
    selected = StablePreferenceSnapshot(identity=preview.publication.identity, revision=7,
        tools=[ToolPreferenceV2(nativeToolName=native, permission="ask", semanticFingerprint=preview.publication.tools[0].semanticFingerprint)])
    context = effective("full_access")
    context["pluginScopeRef"] = "ps_" + "a" * 32
    scope = run_scope.LogicalPluginScope(context["pluginScopeRef"], UUID(context["threadId"]),
        UUID(context["logicalRunId"]), (run_scope.FrozenPluginConfiguration.capture(preview, selected),),
        PluginToolCatalog(), None, AsyncExitStack())
    monkeypatch.setattr(run_scope, "get_plugin_runtime_composition", lambda: SimpleNamespace(logical_scopes={scope.reference: scope}))
    alias = stable_tool_name(preview.publication.identity, native)
    async def invoke():
        return "synthetic"
    entry = PluginToolEntry(ToolIdentity("ci_" + "d" * 32, native), alias, native,
        "ci_" + "d" * 32, 1, preview.publication.toolCatalogDigest,
        StructuredTool(name=alias, description="synthetic", args_schema={}, coroutine=invoke), {}, "unknown", "a" * 64,
        preference_revision=7, plugin_identity=preview.publication.identity)
    return scope, context, entry, {"id": "frozen-call", "name": alias, "args": {}}


@pytest.mark.asyncio
async def test_matching_generation_reconnect_preserves_action_hash(monkeypatch):
    from app.agent.params.middleware.approval.gate import attempt_key
    from app.agent.params.middleware.approval.types import ActionIdentity
    scope, context, entry, call = frozen_fixture(monkeypatch)
    state = {"effective_run_context": context, "messages": [HumanMessage(content="fixture")]}
    runtime = Runtime(ApprovalStore())
    hashes, keys = [], []
    for live in (entry, replace(entry, identity=replace(entry.identity, connector_instance_id="ci_" + "e" * 32),
                               connector_instance_id="ci_" + "e" * 32, generation=2, preference_revision=99, approval_preference="block")):
        middleware = ApprovalPolicyMiddleware(registry_service=PluginToolCatalog({entry.adapter_tool_name: live}))
        response = await middleware.awrap_model_call(ModelRequest(state, runtime, [live.tool]), lambda _: model_handler(call))
        evaluation = response.command.update["permission_evaluations"][0]
        hashes.append(evaluation["action"]["normalizedActionHash"])
        keys.append(attempt_key(ActionIdentity.from_storage(evaluation["identity"])))
    assert hashes[0] == hashes[1]
    assert keys[0] == keys[1]


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ["unverified", "admission", "handler", "exit"])
async def test_plugin_admission_refusal_is_not_an_unknown_engineering_dispatch(monkeypatch, stage):
    from contextlib import asynccontextmanager
    from app.agent.plugin_runtime.registry import PluginRuntimeError
    from app.agent.plugin_runtime.types import ToolPreferenceV2
    from tests.agent.test_plugin_discovery import v2_descriptor

    scope, context, entry, call = frozen_fixture(monkeypatch)
    calls = []

    class Admission:
        @asynccontextmanager
        async def admit_scope(self, descriptor, *, scope_ref):
            if stage == "admission":
                raise PluginRuntimeError("scopeUnavailable")
            yield
            if stage == "exit":
                raise PluginRuntimeError("resultUnknown")

    async def invoke():
        calls.append(call["id"])
        if stage == "handler":
            # The same category after invocation is not a pre-dispatch receipt.
            raise PluginRuntimeError("engineeringConnectionUnavailable")
        return "synthetic"

    wrapped = wrap_plugin_tool(entry.tool.model_copy(update={"coroutine": invoke}),
        descriptor=v2_descriptor(connectionState="storedUnverified" if stage == "unverified" else "connected"),
        native_name=entry.native_tool_name, scope_ref=scope.reference, registry=Admission(),
        frozen_selection=ToolPreferenceV2(nativeToolName=entry.native_tool_name, permission="ask", semanticFingerprint="sha256:" + "a" * 64))
    entry = replace(entry, tool=wrapped)
    middleware = ApprovalPolicyMiddleware(registry_service=PluginToolCatalog({entry.adapter_tool_name: entry}))
    runtime = Runtime(ApprovalStore())
    state = {"effective_run_context": context, "messages": [HumanMessage(content="fixture")]}
    response = await middleware.awrap_model_call(ModelRequest(state, runtime, [wrapped]), lambda _: model_handler(call))
    permitted = {**state, **response.command.update}

    async def handler(request):
        return await wrapped.ainvoke({**request.tool_call, "type": "tool_call"})

    result = await middleware.awrap_tool_call(ToolRequest(permitted, runtime, call), handler)
    assert result.status == "error" and result.tool_call_id == call["id"]
    attempts = [value for (namespace, _), value in runtime.store.values.items() if namespace[:2] == ("approval", "execution-attempts")]
    assert len(attempts) == 1
    if stage in {"unverified", "admission"}:
        assert result.content == ("engineeringConnectionUnavailable" if stage == "unverified" else "scopeUnavailable")
        assert calls == [] and attempts[0]["state"] == "completed" and attempts[0]["resultStatus"] == "tool_error"
    else:
        assert result.content == "EXECUTION_RESULT_UNKNOWN"
        assert calls == [call["id"]] and attempts[0]["state"] == "unknown"


@pytest.mark.asyncio
@pytest.mark.parametrize("unknown", [False, True])
async def test_prior_claim_never_dispatches_twice_after_matching_reconnect(monkeypatch, unknown):
    scope, context, entry, call = frozen_fixture(monkeypatch)
    state = {"effective_run_context": context, "messages": [HumanMessage(content="fixture")]}
    runtime = Runtime(ApprovalStore())
    dispatched = []
    async def handler(request):
        dispatched.append(request.tool_call["id"])
        if unknown:
            raise ConnectionResetError("synthetic unknown after dispatch")
        from langchain_core.messages import ToolMessage
        return ToolMessage(content="done", tool_call_id=call["id"])
    results = []
    for generation in (1, 2):
        live = replace(entry, generation=generation, connector_instance_id="ci_" + str(generation) * 32,
                       identity=replace(entry.identity, connector_instance_id="ci_" + str(generation) * 32))
        middleware = ApprovalPolicyMiddleware(registry_service=PluginToolCatalog({live.adapter_tool_name: live}))
        response = await middleware.awrap_model_call(ModelRequest(state, runtime, [live.tool]), lambda _: model_handler(call))
        results.append(await middleware.awrap_tool_call(ToolRequest({**state, **response.command.update}, runtime, call), handler))
    assert dispatched == [call["id"]]
    assert results[1].status == "error" and "EXECUTION_RESULT_UNKNOWN" in results[1].content
    assert len(runtime.store.values) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("decision", ["approve", "reject"])
async def test_pending_frozen_plugin_uses_official_command_resume(monkeypatch, decision):
    from langchain.agents import create_agent
    from langchain.agents.middleware import AgentMiddleware
    from langchain_core.messages import AIMessage
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.store.memory import InMemoryStore
    from langgraph.types import Command
    from tests.agent.test_approval_hitl import Model
    scope, context, entry, call = frozen_fixture(monkeypatch)
    context.update(permissionProfile="ask_user", sandboxNetworkMode="offline", reviewerRoute="human")
    calls = []
    async def invoke():
        calls.append(call["id"])
        return "synthetic result"
    entry = replace(entry, tool=entry.tool.model_copy(update={"coroutine": invoke}))
    middleware = ApprovalPolicyMiddleware(registry_service=PluginToolCatalog({entry.adapter_tool_name: entry}))
    class FrozenContext(AgentMiddleware):
        async def abefore_agent(self, state, runtime):
            return {"effective_run_context": context}
    graph = create_agent(Model(responses=[AIMessage(content="", tool_calls=[call]), AIMessage(content="done")]),
        tools=[entry.tool], middleware=[FrozenContext(), middleware], checkpointer=InMemorySaver(), store=InMemoryStore())
    config = {"configurable": {"thread_id": context["threadId"]}}
    first = await graph.ainvoke({"messages": [{"role": "user", "content": "fixture"}]}, config)
    pending = first["pending_permission_actions"][0]
    resumed_entry = replace(entry, generation=2, identity=replace(entry.identity, connector_instance_id="ci_" + "f" * 32),
                            connector_instance_id="ci_" + "f" * 32, preference_revision=99, approval_preference="block")
    middleware.registry_service = PluginToolCatalog({entry.adapter_tool_name: resumed_entry})
    final = await graph.ainvoke(Command(resume={first["__interrupt__"][0].id: {"decisions": [{"type": decision}]}}), config)
    assert calls == ([call["id"]] if decision == "approve" else [])
    assert final["effective_run_context"] == context
    assert final["permission_evaluations"][0]["action"]["normalizedActionHash"] == pending["action"]["normalizedActionHash"]
    assert not final.get("pending_permission_actions")


@pytest.mark.asyncio
@pytest.mark.parametrize("drift", ["catalog", "identity", "scope", "logical", "permit"])
async def test_contract_scope_or_permit_drift_has_zero_dispatch(monkeypatch, drift):
    from uuid import uuid4
    scope, context, entry, call = frozen_fixture(monkeypatch)
    state = {"effective_run_context": context, "messages": [HumanMessage(content="fixture")]}
    runtime = Runtime(ApprovalStore())
    middleware = ApprovalPolicyMiddleware(registry_service=PluginToolCatalog({entry.adapter_tool_name: entry}))
    response = await middleware.awrap_model_call(ModelRequest(state, runtime, [entry.tool]), lambda _: model_handler(call))
    pending = {**state, **response.command.update}
    if drift == "catalog":
        entry = replace(entry, schema_digest="sha256:" + "0" * 64)
    elif drift == "identity":
        entry = replace(entry, plugin_identity=entry.plugin_identity.model_copy(update={"packageId": "other"}))
    elif drift == "scope":
        context["pluginScopeRef"] = "ps_" + "b" * 32
    elif drift == "logical":
        context["logicalRunId"] = str(uuid4())
    else:
        pending["execution_permits"][0]["identity"]["threadId"] = str(uuid4())
    middleware.registry_service = PluginToolCatalog({entry.adapter_tool_name: entry})
    calls = []
    async def handler(request):
        calls.append(1)
    result = await middleware.awrap_tool_call(ToolRequest(pending, runtime, call), handler)
    assert result.status == "error" and calls == [] and runtime.store.values == {}


@pytest.mark.asyncio
async def test_real_mcp_discovery_matching_generation_keeps_original_claim(monkeypatch):
    from contextlib import AsyncExitStack, asynccontextmanager
    from uuid import uuid4
    from app.agent.plugin_runtime import run_scope
    from app.agent.plugin_runtime.discovery import canonical_digest, normalize_tools
    from app.agent.plugin_runtime.preferences import StablePreferenceSnapshot
    from app.agent.plugin_runtime.types import InstalledPluginPublicationV1, VerifiedToolPreviewV1, ToolPreferenceV2
    from app.agent.params.middleware.approval.normalizer import ActionNormalizer
    from app.agent.params.middleware.approval.gate import ExecutionGate, ExecutionAttemptRepository, ExecutionPermit, ExecutionGateError, attempt_key
    from tests.agent.test_approval_gate import action_and_identity
    from tests.agent.test_plugin_contract_schema import publication
    from tests.agent.test_plugin_discovery import v2_descriptor
    scope, context, _, _ = frozen_fixture(monkeypatch)
    server = FastMCP("matching-reconnect")
    calls = []
    @server.tool
    def inspect() -> str:
        """Synthetic side effect count, not engineering software."""
        calls.append(1)
        return "observed"
    async with Client(server) as client:
        declarations = normalize_tools(await client.list_tools())
    digest = canonical_digest({"normalizationVersion": 1, "tools": declarations})
    preview = VerifiedToolPreviewV1(InstalledPluginPublicationV1.model_validate({
        **publication(), "toolCatalogDigest": digest,
        "tools": [{**item, "semanticFingerprint": "sha256:" + "a" * 64} for item in declarations],
    }))
    selected = StablePreferenceSnapshot(identity=preview.publication.identity, revision=1,
        tools=[ToolPreferenceV2(nativeToolName="inspect", permission="ask", semanticFingerprint="sha256:" + "a" * 64)])
    scope = replace(scope, configurations=(run_scope.FrozenPluginConfiguration.capture(preview, selected),))
    class Admission:
        @asynccontextmanager
        async def admit_scope(self, descriptor, *, scope_ref):
            assert scope_ref == scope.reference
            yield
    gate = ExecutionGate(ExecutionAttemptRepository(ApprovalStore()))
    actions, identities = [], []
    _, base_identity = action_and_identity()
    for generation in (1, 2):
        descriptor = v2_descriptor(toolCatalogDigest=digest, generation=generation,
            connectorInstanceId="ci_" + str(generation) * 32)
        async with discover_connector(descriptor, expected_digest=digest, client_factory=lambda _: Client(server)) as discovered:
            tool = discovered.catalog.tools[0]
            action = ActionNormalizer().normalize({"name": tool.name, "args": {}}, mcp_registry=discovered.catalog.for_scope(scope))
            identity = replace(base_identity, normalized_action_hash=action.normalized_action_hash)
            actions.append(action.normalized_action_hash)
            identities.append(attempt_key(identity))
            wrapped = wrap_plugin_tool(tool, descriptor=descriptor, native_name="inspect",
                frozen_selection=selected.tools[0], scope_ref=scope.reference, registry=Admission())
            async def handler():
                return await wrapped.ainvoke({})
            permit = ExecutionPermit.issue(permit_id=uuid4(), identity=identity)
            if generation == 1:
                await gate.dispatch(action=action, identity=identity, permit=permit, handler=handler)
            else:
                with pytest.raises(ExecutionGateError, match="EXECUTION_RESULT_UNKNOWN"):
                    await gate.dispatch(action=action, identity=identity, permit=permit, handler=handler)
    assert actions[0] == actions[1] and identities[0] == identities[1] and calls == [1]


@pytest.mark.asyncio
@pytest.mark.parametrize("outcome", ["completed", "unknown", "reject", "harddeny", "contract", "next-run"])
async def test_production_borrow_reconnect_official_resume_and_existing_claim(monkeypatch, outcome):
    from contextlib import asynccontextmanager
    from uuid import UUID, uuid4
    from langchain.agents import create_agent
    from langchain.agents.middleware import AgentMiddleware
    from langchain_core.messages import AIMessage
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.store.memory import InMemoryStore
    from langgraph.types import Command
    from app.agent.plugin_runtime import run_scope
    from app.agent.plugin_runtime.composition import PluginRuntimeComposition
    from app.agent.plugin_runtime.discovery import canonical_digest, normalize_tools
    from app.agent.plugin_runtime.preferences import StablePreferenceSnapshot
    from app.agent.plugin_runtime.types import HostSnapshotV2, InstalledPluginPublicationV1, VerifiedToolPreviewV1, ToolPreferenceV2
    from app.agent.params.middleware.approval.normalizer import ActionNormalizer
    from app.agent.params.middleware.approval.gate import ExecutionGate, ExecutionAttemptRepository, ExecutionPermit, ExecutionGateError, attempt_key
    from app.agent.params.middleware.approval.types import ActionIdentity
    from app.agent.plugin_runtime.registry import PluginRuntimeError
    from tests.agent.test_plugin_contract_schema import publication, snapshot as v2_snapshot
    from tests.agent.test_approval_hitl import Model

    scope, context, _, call = frozen_fixture(monkeypatch)
    context.update(permissionProfile="ask_user", sandboxNetworkMode="offline", reviewerRoute="human")
    calls = []
    server = FastMCP("real-retained-resource-splice")
    @server.tool
    def inspect() -> str:
        """Synthetic effect count, no engineering software."""
        calls.append(1)
        if outcome == "unknown":
            raise RuntimeError("synthetic failure after dispatch")
        return "synthetic result"
    async with Client(server) as client:
        declarations = normalize_tools(await client.list_tools())
    digest = canonical_digest({"normalizationVersion": 1, "tools": declarations})
    preview = VerifiedToolPreviewV1(InstalledPluginPublicationV1.model_validate({
        **publication(), "toolCatalogDigest": digest,
        "tools": [{**item, "semanticFingerprint": "sha256:" + "a" * 64} for item in declarations],
    }))
    selected = StablePreferenceSnapshot(identity=preview.publication.identity, revision=1,
        tools=[ToolPreferenceV2(nativeToolName="inspect", permission="ask", semanticFingerprint="sha256:" + "a" * 64)])
    frozen = run_scope.FrozenPluginConfiguration.capture(preview, selected)
    composition = PluginRuntimeComposition()
    registry = composition.registry
    await registry.publish(preview.publication)
    resource = frozen.resource.model_dump(mode="json")
    def host_snapshot(generation):
        payload = v2_snapshot()
        payload["revision"] = generation
        payload["connectors"] = [{**payload["connectors"][0], **resource,
            "connectorInstanceId": "ci_" + str(generation) * 32,
            "generation": generation, "connectionState": "connected"}]
        payload["installations"] = [{"resource": resource, "enabled": True, "generation": generation}]
        payload["executionObservations"] = [{"resource": resource, "generation": generation,
            "sequence": generation, "state": "idle", "ageMilliseconds": 0}]
        return HostSnapshotV2.model_validate(payload, context={"publications": {"dlubal-rfem": preview.publication}})
    initial = host_snapshot(1)
    descriptor1 = initial.connectors[0]
    await registry.replace(initial)
    async with discover_connector(descriptor1, expected_digest=digest, client_factory=lambda _: Client(server)) as ready:
        assert await registry.attached(initial.hostGeneration, initial.revision, descriptor1, ready)
    scope = replace(scope, configurations=(frozen,), _plugins=(run_scope.CapturedPluginInput(preview, descriptor1, selected),))
    await registry.acquire_scope(scope)
    composition.logical_scopes[scope.reference] = scope
    monkeypatch.setattr(run_scope, "get_plugin_runtime_composition", lambda: composition)
    discoveries = []
    @asynccontextmanager
    async def fixture_discovery(descriptor, **kwargs):
        discoveries.append(descriptor.generation)
        async with discover_connector(descriptor, client_factory=lambda _: Client(server), **kwargs) as discovered:
            yield discovered
    monkeypatch.setattr(run_scope, "discover_connector", fixture_discovery)
    class FrozenContext(AgentMiddleware):
        async def abefore_agent(self, state, runtime):
            return {"effective_run_context": context}
    model = Model(responses=[AIMessage(content="", tool_calls=[]), AIMessage(content="done")])
    checkpointer, store = InMemorySaver(), InMemoryStore()
    config = {"configurable": {"thread_id": context["threadId"]}}
    def graph_for(catalog):
        return create_agent(model, tools=catalog.tools,
            middleware=[FrozenContext(), ApprovalPolicyMiddleware(registry_service=catalog)],
            checkpointer=checkpointer, store=store)
    try:
        async with run_scope.borrow_logical_catalog(scope) as first_catalog:
            call = {"id": "retained-call", "name": first_catalog.tools[0].name, "args": {}}
            model.responses[0] = AIMessage(content="", tool_calls=[call])
            first = await graph_for(first_catalog).ainvoke({"messages": [{"role": "user", "content": "fixture"}]}, config)
        pending = first["pending_permission_actions"][0]
        original_identity = ActionIdentity.from_storage(pending["identity"])
        assert calls == []
        replacement = host_snapshot(2)
        descriptor2 = replacement.connectors[0]
        await registry.replace(replacement)
        async with discover_connector(descriptor2, expected_digest=digest, client_factory=lambda _: Client(server)) as ready:
            assert await registry.attached(replacement.hostGeneration, replacement.revision, descriptor2, ready)
        assert await registry.resource_connection(frozen.resource) == descriptor2
        if outcome == "contract":
            @server.tool
            def unexpected() -> str:
                """Unexpected declaration must not enter original scope."""
                return "changed"
            with pytest.raises(PluginRuntimeError, match="toolCatalogMismatch"):
                async with run_scope.borrow_logical_catalog(scope):
                    pytest.fail("changed signed contract accepted")
            assert calls == []
            return
        async with run_scope.borrow_logical_catalog(scope) as second_catalog:
            if outcome == "harddeny":
                assert await registry.drain(descriptor2.connectorInstanceId, 2) == 0
            decision = "reject" if outcome == "reject" else "approve"
            final = await graph_for(second_catalog).ainvoke(
                Command(resume={first["__interrupt__"][0].id: {"decisions": [{"type": decision}]}}), config)
            assert final["effective_run_context"] == context
            assert calls == ([] if outcome in {"reject", "harddeny"} else [1])
            if outcome != "reject":
                action = ActionNormalizer().normalize(call, mcp_registry=second_catalog.for_scope(scope))
                identity = replace(original_identity, normalized_action_hash=action.normalized_action_hash)
                assert attempt_key(identity) == attempt_key(original_identity)
                assert action.tool_identity.connector_instance_id == descriptor2.connectorInstanceId
                assert pending["action"]["toolIdentity"]["connectorInstanceId"] == descriptor1.connectorInstanceId
                async def handler():
                    return await second_catalog.tools[0].ainvoke({})
                with pytest.raises(ExecutionGateError, match="EXECUTION_RESULT_UNKNOWN"):
                    await ExecutionGate(ExecutionAttemptRepository(store)).dispatch(action=action, identity=identity,
                        permit=ExecutionPermit.issue(permit_id=uuid4(), identity=identity), handler=handler)
                assert calls == ([] if outcome == "harddeny" else [1])
            assert discoveries == [1, 2]
        if outcome == "next-run":
            previous_context = dict(context)
            await registry.release_scope(scope.reference)
            composition.logical_scopes.pop(scope.reference)
            scope = replace(scope, reference="ps_" + uuid4().hex, logical_run_id=uuid4(),
                _plugins=(run_scope.CapturedPluginInput(preview, descriptor2, selected),))
            await registry.acquire_scope(scope)
            composition.logical_scopes[scope.reference] = scope
            context = {**context, "logicalRunId": str(scope.logical_run_id), "pluginScopeRef": scope.reference}
            async with run_scope.borrow_logical_catalog(scope) as next_catalog:
                next_call = {**call, "id": "next-logical-call"}
                model.responses = [AIMessage(content="", tool_calls=[next_call]), AIMessage(content="next done")]
                model.i = 0
                next_graph = graph_for(next_catalog)
                next_state = await next_graph.ainvoke(
                    {"messages": [{"role": "user", "content": "next logical task"}]}, config)
                next_pending = next_state["pending_permission_actions"][0]
                assert next_state["effective_run_context"] == context != previous_context
                assert next_pending["identity"]["logicalRunId"] == str(scope.logical_run_id)
                assert next_pending["identity"]["toolCallId"] == next_call["id"]
                assert calls == [1]
                ended = await next_graph.ainvoke(Command(resume={next_state["__interrupt__"][0].id:
                    {"decisions": [{"type": "approve"}]}}), config)
                assert calls == [1, 1]
                assert not ended.get("pending_permission_actions")
                with pytest.raises(PluginRuntimeError, match="scopeUnavailable"):
                    ApprovalPolicyMiddleware._scope_registry(next_catalog,
                        EffectiveRunContext.model_validate(previous_context))
    finally:
        await registry.release_scope(scope.reference)
        composition.logical_scopes.pop(scope.reference, None)


@pytest.mark.asyncio
@pytest.mark.parametrize("annotations,expected", [
    ({"readOnlyHint": True, "destructiveHint": False}, "read_only"),
    ({"readOnlyHint": False, "destructiveHint": False}, "write"),
    ({"readOnlyHint": False, "destructiveHint": True}, "destructive"),
    ({"readOnlyHint": True, "destructiveHint": True}, "unknown"),
])
async def test_signed_frozen_annotation_risk_matches_real_adapter_and_policy(monkeypatch, annotations, expected):
    from app.agent.plugin_runtime import run_scope
    from app.agent.plugin_runtime.discovery import canonical_digest, normalize_tools
    from app.agent.plugin_runtime.preferences import StablePreferenceSnapshot
    from app.agent.plugin_runtime.types import InstalledPluginPublicationV1, VerifiedToolPreviewV1, ToolPreferenceV2
    from app.agent.params.middleware.approval.normalizer import ActionNormalizer
    from app.agent.params.middleware.approval.policy import PermissionPolicy
    from app.agent.run_context import EffectiveRunContext
    from tests.agent.test_plugin_contract_schema import publication
    from tests.agent.test_plugin_discovery import v2_descriptor
    scope, _, _, _ = frozen_fixture(monkeypatch)
    server = FastMCP("signed-annotation-parity")
    @server.tool(annotations=annotations)
    def inspect() -> str:
        """Synthetic declared tool; no engineering software."""
        return "synthetic"
    async with Client(server) as client:
        declarations = normalize_tools(await client.list_tools())
    digest = canonical_digest({"normalizationVersion": 1, "tools": declarations})
    preview = VerifiedToolPreviewV1(InstalledPluginPublicationV1.model_validate({
        **publication(), "toolCatalogDigest": digest,
        "tools": [{**item, "semanticFingerprint": "sha256:" + "a" * 64} for item in declarations],
    }))
    selected = StablePreferenceSnapshot(identity=preview.publication.identity, revision=1,
        tools=[ToolPreferenceV2(nativeToolName="inspect", permission="ask", semanticFingerprint="sha256:" + "a" * 64)])
    scope = replace(scope, configurations=(run_scope.FrozenPluginConfiguration.capture(preview, selected),))
    async with discover_connector(v2_descriptor(toolCatalogDigest=digest), expected_digest=digest,
                                  client_factory=lambda _: Client(server)) as discovered:
        entry = next(iter(discovered.catalog.tools_by_adapter_name.values()))
        assert entry.risk == expected
        action = ActionNormalizer().normalize({"name": entry.adapter_tool_name, "args": {}},
            mcp_registry=discovered.catalog.for_scope(scope))
        assert action.risk == entry.risk == expected
        assert action.normalized_payload["annotationRevision"] == entry.annotation_revision
        later_entry = replace(entry, risk="unknown" if expected != "unknown" else "read_only",
                              annotation_revision="f" * 64)
        later_action = ActionNormalizer().normalize({"name": entry.adapter_tool_name, "args": {}},
            mcp_registry=PluginToolCatalog({entry.adapter_tool_name: later_entry}).for_scope(scope))
        assert later_action.risk == expected
        assert later_action.normalized_action_hash == action.normalized_action_hash
        if expected == "read_only":
            for profile in ("ask_user", "auto_review"):
                context = EffectiveRunContext.model_validate(effective(profile))
                decision = PermissionPolicy().evaluate(profile=profile, action=action, effective=context, matching_grant=None)
                assert decision.route == "allow" and decision.reason_code == "BASELINE_ACTION_ALLOWED"
