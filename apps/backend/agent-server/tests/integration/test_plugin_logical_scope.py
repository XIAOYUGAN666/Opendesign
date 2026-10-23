"""Production admission/factory with official HITL and an isolated T01 adapter.

No Host retention, real Provider credential, Workspace API or engineering proof.
"""
from contextlib import asynccontextmanager
from copy import deepcopy
from types import SimpleNamespace
from uuid import uuid4

import pytest
from deepagents import create_deep_agent
from fastmcp import Client, FastMCP
from langchain.agents.middleware import AgentMiddleware, HumanInTheLoopMiddleware
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

import app.agent.agent as production
import app.security.auth as auth_module
from app.agent.run_context import EffectiveRunContext
from app.agent.params.middleware.workspace_session.middleware import WorkspaceSessionMiddleware
from app.agent.params.middleware.approval.state import ApprovalMiddlewareState
from app.agent.plugin_runtime import run_scope
from app.agent.plugin_runtime.composition import PluginRuntimeComposition
from app.agent.plugin_runtime.discovery import discover_connector, canonical_digest, normalize_tools
from app.agent.plugin_runtime.preferences import PluginPreferences, PublicPluginPreferenceStoreAdapter
from app.agent.plugin_runtime.types import InstalledPluginPublicationV1, VerifiedToolPreviewV1, ConnectorDescriptorV2, HostSnapshotV2
from app.agent.plugin_runtime.registry import PluginRuntimeError
from app.workspaces.thread_binding import ThreadBinding
from tests.agent.test_plugin_preferences import Store
from tests.agent.test_plugin_contract_schema import publication, descriptor
from tests.agent.test_effective_run_context import _profile


class BoundModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


@pytest.mark.asyncio
async def test_factory_finally_keeps_hitl_scope_and_next_message_captures_latest_configuration(monkeypatch, tmp_path):
    composition = PluginRuntimeComposition()
    monkeypatch.setattr(run_scope, "get_plugin_runtime_composition", lambda: composition)
    profile, workspace, thread = _profile(), uuid4(), uuid4()
    monkeypatch.setenv("E2B_API_KEY", "isolated-test-admission")
    monkeypatch.setenv("API_SERVER_URL", "http://127.0.0.1:8001")
    monkeypatch.setenv("API_SERVER_AGENT_TOKEN", "isolated-test-attachment")

    async def bound(_thread):
        return {"graph_schema_version": auth_module.GRAPH_SCHEMA_VERSION}, ThreadBinding(workspace, 1)

    async def ignore(*args, **kwargs):
        return None

    async def frozen_profile():
        return profile

    monkeypatch.setattr(auth_module, "_bound_thread_metadata", bound)
    monkeypatch.setattr(auth_module, "_revalidate_binding", ignore)
    monkeypatch.setattr(auth_module, "_capture_permission_profile", frozen_profile)
    closed, captures, observations = [], [], []
    snapshot_roots = []

    def make_snapshot():
        root = tmp_path / uuid4().hex
        root.mkdir()
        snapshot_roots.append(root)
        return SimpleNamespace(root=root, discovery_sources=("/skills/",), close=lambda: closed.append("skills"))

    monkeypatch.setattr(run_scope, "get_skill_runtime_registry", lambda: SimpleNamespace(make_run_snapshot=make_snapshot))
    server = FastMCP("logical-scope-fixture")
    calls = []

    @server.tool
    def inspect() -> str:
        """Inspect the isolated fixture."""
        calls.append("inspect")
        return "observed"

    async with Client(server) as client:
        declarations = normalize_tools(await client.list_tools())
    digest = canonical_digest({"normalizationVersion": 1, "tools": declarations})
    payload = publication()
    payload["tools"] = [{**tool, "semanticFingerprint": "sha256:" + "a" * 64} for tool in declarations]
    payload["toolCatalogDigest"] = digest
    payload["configuration"]["ordinarySchema"] = {
        "type": "object", "additionalProperties": False,
        "properties": {"units": {"type": "string"}, "nested": {"type": "object"}},
    }
    payload["configuration"]["values"] = {"units": "mm", "nested": {"precision": [3]}}
    preferences = PluginPreferences(PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())), composition.writer_lock)

    @asynccontextmanager
    async def capture_inputs(thread_id, logical_run_id, *, scope_ref):
        preview = VerifiedToolPreviewV1(InstalledPluginPublicationV1.model_validate(deepcopy(payload)))
        if preview.publication.resourceRevision != preview.publication.configuration.effectiveResourceRevision:
            raise PluginRuntimeError("resourceNotReady")
        value = {**descriptor(), **preview.publication.model_dump(include=set(run_scope.PluginResourceReferenceV2.model_fields)),
            "connectionState": "connected", "ordinaryConfiguration": deepcopy(preview.publication.configuration.values)}
        value["generation"] = len(captures) + 1
        connection = ConnectorDescriptorV2.model_validate(value, context={"publications": {"dlubal-rfem": preview.publication}})
        selected = await preferences.read(connection.identity, preview)
        registry = composition.registry
        if registry.host_generation is not None:
            old = await registry.preview("dlubal-rfem")
            await registry.replace(HostSnapshotV2.model_validate({
                "schemaVersion": 2, "hostGeneration": registry.host_generation,
                "revision": registry.revision + 1, "leaseTtlSeconds": 30,
                "connectors": [], "installations": [{"resource": registry.resource(old.publication).model_dump(), "enabled": False, "generation": len(captures)}],
                "executionObservations": [],
            }))
        await registry.publish(preview.publication)
        snapshot_payload = {
            "schemaVersion": 2, "hostGeneration": registry.host_generation or str(uuid4()),
            "revision": registry.revision + 1, "leaseTtlSeconds": 30,
            "connectors": [value], "installations": [{"resource": registry.resource(preview.publication).model_dump(), "enabled": True, "generation": connection.generation}],
            "executionObservations": [{"resource": registry.resource(preview.publication).model_dump(), "generation": connection.generation,
                "sequence": connection.generation, "state": "idle", "ageMilliseconds": 0}],
        }
        snapshot = HostSnapshotV2.model_validate(snapshot_payload, context=await registry.snapshot_context())
        await registry.replace(snapshot)
        await registry.attached(snapshot.hostGeneration, snapshot.revision, connection, object())
        plugin = run_scope.CapturedPluginInput(preview, connection, selected)
        await registry.acquire_scope(SimpleNamespace(reference=scope_ref, thread_id=thread_id, _plugins=(plugin,)))
        captures.append(scope_ref)
        try:
            yield run_scope.CapturedScopeInputs((plugin,))
        finally:
            await registry.release_scope(scope_ref)
            closed.append(scope_ref)

    connections = []

    @asynccontextmanager
    async def discover_frozen(connection, **kwargs):
        import asyncio
        task = asyncio.current_task()
        connections.append(("open", task))
        try:
            async with discover_connector(connection, client_factory=lambda _: Client(server), **kwargs) as discovered:
                yield discovered
        finally:
            assert asyncio.current_task() is task
            connections.append(("close", task))

    monkeypatch.setattr(run_scope, "discover_connector", discover_frozen)

    revoked = False
    original_admit_scope = composition.registry.admit_scope

    @asynccontextmanager
    async def admit_scope(_descriptor, *, scope_ref):
        assert run_scope.resolve_logical_scope(scope_ref, thread).reference == scope_ref
        if revoked:
            raise PluginRuntimeError("credentialRevoked")
        async with original_admit_scope(_descriptor, scope_ref=scope_ref):
            yield

    composition.capture_scope_inputs = capture_inputs
    composition.registry.admit_scope = admit_scope
    pending = None

    async def read_pending(_thread):
        return pending

    # External checkpoint transport is replaced; admission and factory are real.
    from app.agent.approval_state import ApprovalStateClient
    monkeypatch.setattr(ApprovalStateClient, "read_pending", lambda self, tid: read_pending(tid))
    import app.workspace_runtime.environment as environment
    monkeypatch.setattr(environment, "load_permission_profile_control_environment", lambda _: object())

    @asynccontextmanager
    async def open_workspace(*, config, runtime):
        scope = run_scope.resolve_logical_scope(config["configurable"][run_scope.PLUGIN_SCOPE_KEY], thread)
        effective = EffectiveRunContext(thread_id=thread, logical_run_id=scope.logical_run_id,
            workspace_id=workspace, workspace_binding_version=1, permission_profile="ask_user",
            permission_profile_revision=profile.revision, reviewer_route="human", plugin_scope_ref=scope.reference)
        yield production.OpenWorkspaceExecution(SimpleNamespace(backend=None, finish_if_started=ignore), effective)

    monkeypatch.setattr(production, "open_workspace_execution", open_workspace)
    checkpoint = InMemorySaver()
    model = BoundModel(responses=[
        AIMessage(content="", tool_calls=[{"name": "dlubal_rfem__inspect", "args": {}, "id": "inspect-1"}]),
        AIMessage(content="done"), AIMessage(content="next"),
    ])

    class PersistContext(WorkspaceSessionMiddleware):
        state_schema = ApprovalMiddlewareState

    def build(**kwargs):
        effective = kwargs.get("effective_run_context")
        if effective is not None:
            current = run_scope.resolve_logical_scope(effective.plugin_scope_ref, thread)
            assert kwargs["skills_sources"] is current.skills.discovery_sources
            observations.append((current.logical_run_id, current.configurations[0].configuration_revision,
                current.configurations[0].values, kwargs["skills_root"]))
        return create_deep_agent(model=model, tools=(kwargs.get("plugin_catalog") or run_scope.PluginToolCatalog()).tools,
            middleware=([PersistContext(kwargs["workspace_session"], effective)] if effective else []) +
                [HumanInTheLoopMiddleware(interrupt_on={"dlubal_rfem__inspect": True})], checkpointer=checkpoint)

    monkeypatch.setattr(production, "build_agent_graph", build)
    ctx = SimpleNamespace(user=SimpleNamespace(identity="ui"))

    async def admit(command=None):
        value = {"thread_id": thread, "kwargs": {"input": {"messages": [{"role": "user", "content": "fixture"}]}}}
        if command:
            value["kwargs"]["command"] = command
        assert await auth_module.deny_thread_run(ctx, value)
        config = value["kwargs"]["config"]
        config["configurable"].update(thread_id=str(thread), run_id=str(uuid4()))
        return config

    config_a = await admit()
    scope_a = run_scope.resolve_logical_scope(config_a["configurable"][run_scope.PLUGIN_SCOPE_KEY], thread)
    # A queued physical factory may enter only after later configuration saves.
    # The production admission already captured revision 1 before that delay.
    payload["configuration"]["values"]["nested"]["precision"].append(9)
    payload["configuration"]["values"]["units"] = "m"
    payload["configuration"]["revision"] = payload["configurationRevision"] = 2
    current_preview = VerifiedToolPreviewV1(InstalledPluginPublicationV1.model_validate(payload))
    current_preferences = await preferences.read(current_preview.publication.identity, current_preview)
    await preferences.update(current_preview.publication.identity, current_preview, current_preferences.revision,
        [current_preferences.selection("inspect").model_copy(update={"permission": "disabled"})])
    async with production.agent(config_a, SimpleNamespace(execution_runtime=object())) as graph:
        result = await graph.ainvoke({"messages": [{"role": "user", "content": "inspect"}]}, config_a)
        assert result["__interrupt__"]
    assert not closed and len(captures) == 1
    assert len(snapshot_roots) == 1
    assert [kind for kind, _ in connections] == ["open", "close"]
    stored = result["effective_run_context"]
    assert stored["pluginScopeRef"] == scope_a.reference
    assert "units" not in str(stored) and "ordinaryConfiguration" not in str(stored)
    pending = SimpleNamespace(effective_run_context=EffectiveRunContext.model_validate(stored))
    resumed_config = await admit({"resume": {"decisions": [{"type": "approve"}]}})
    assert resumed_config["configurable"]["run_id"] != config_a["configurable"]["run_id"]
    async with production.agent(resumed_config, SimpleNamespace(execution_runtime=object())) as graph:
        resumed = await graph.ainvoke(Command(resume={"decisions": [{"type": "approve"}]}), resumed_config)
    assert captures == [scope_a.reference] and calls == ["inspect"]
    assert [kind for kind, _ in connections] == ["open", "close", "open", "close"]
    assert observations[0][1:3] == observations[1][1:3] == (1, scope_a.configurations[0].values)
    assert scope_a.configurations[0].values["nested"]["precision"] == (3,)
    assert scope_a.configurations[0].values["units"] == "mm"
    assert observations[0][3] == observations[1][3] == snapshot_roots[0]
    assert len(snapshot_roots) == 1
    assert resumed["effective_run_context"]["logicalRunId"] == str(scope_a.logical_run_id)
    pending = None
    config_b = await admit()
    async with production.agent(config_b, SimpleNamespace(execution_runtime=object())) as graph:
        await graph.ainvoke({"messages": [{"role": "user", "content": "next"}]}, config_b)
    assert observations[-1][1] == 2 and observations[-1][0] != scope_a.logical_run_id
    assert observations[-1][2]["nested"]["precision"] == (3, 9)
    assert observations[-1][3] == snapshot_roots[1] != snapshot_roots[0]
    assert scope_a.configurations[0].selection.selection("inspect").permission == "ask"
    assert run_scope.resolve_logical_scope(config_b["configurable"][run_scope.PLUGIN_SCOPE_KEY], thread).configurations[0].selection.selection("inspect").permission == "disabled"
    assert [kind for kind, _ in connections] == ["open", "close"] * 3
    revoked = True
    with pytest.raises(PluginRuntimeError, match="credentialRevoked"):
        async with run_scope.borrow_logical_catalog(scope_a) as catalog:
            await catalog.tools[0].ainvoke({})
    assert calls == ["inspect"]
    # Changing the live directory never silently updates a retained scope.
    @server.tool
    def unexpected() -> str:
        """An unexpected fixture declaration."""
        return "changed"

    with pytest.raises(PluginRuntimeError, match="toolCatalogMismatch"):
        async with run_scope.borrow_logical_catalog(scope_a):
            pytest.fail("changed live directory must not become callable")
    assert [kind for kind, _ in connections] == ["open", "close"] * 5
    assert captures == [scope_a.reference, config_b["configurable"][run_scope.PLUGIN_SCOPE_KEY]]
    assert calls == ["inspect"]
    @asynccontextmanager
    async def unavailable_transport(*args, **kwargs):
        raise RuntimeError("PRIVATE-MARKER")
        yield  # pragma: no cover - gives the failing external boundary its context contract.

    with monkeypatch.context() as transport_failure:
        transport_failure.setattr(run_scope, "discover_connector", unavailable_transport)
        with pytest.raises(PluginRuntimeError, match="connectorUnavailable") as sanitized:
            async with run_scope.borrow_logical_catalog(scope_a):
                pytest.fail("unavailable transport must not become callable")
        assert "PRIVATE-MARKER" not in str(sanitized.value)
    assert len(composition.logical_scopes) == 2 and not closed
    payload["resourceRevision"] = 2
    payload["configuration"]["pendingApply"] = (
        payload["resourceRevision"] != payload["configuration"]["effectiveResourceRevision"])
    with pytest.raises(auth_module.Auth.exceptions.HTTPException) as error:
        await admit()
    assert error.value.detail == "resourceNotReady"
    assert len(captures) == 2 and len(composition.logical_scopes) == 2 and not closed
    for ref in list(composition.logical_scopes):
        await run_scope.release_logical_scope(ref, thread)
    pending = SimpleNamespace(effective_run_context=EffectiveRunContext.model_validate(stored))
    with pytest.raises(auth_module.Auth.exceptions.HTTPException) as unavailable:
        await admit({"resume": {"decisions": [{"type": "approve"}]}})
    assert unavailable.value.detail == "scopeUnavailable" and len(captures) == 2
