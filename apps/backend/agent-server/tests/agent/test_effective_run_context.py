from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest

import app.agent.agent as agent_module
from app.agent.run_context import EffectiveRunContext, reviewer_route_for_profile
from app.permission_profile.composition import (
    create_application_permission_profile_composition,
)
from app.permission_profile.repository import (
    PermissionProfileError,
    PermissionProfileRepository,
)
from app.permission_profile.types import ApplicationPermissionProfile


class InMemoryStore:
    def __init__(self, value: dict[str, object] | None = None) -> None:
        self.value = value

    async def aget(self, _namespace: tuple[str, ...], _key: str) -> object | None:
        return None if self.value is None else SimpleNamespace(value=self.value)

    async def aput(
        self,
        _namespace: tuple[str, ...],
        _key: str,
        value: dict[str, object],
        **_kwargs: object,
    ) -> None:
        self.value = value


def _profile(profile: str = "ask_user") -> ApplicationPermissionProfile:
    return ApplicationPermissionProfile(
        profile=profile,
        revision=7,
        schemaVersion=1,
        updatedAt="2026-09-11T00:00:00Z",
    )


def test_effective_context_is_strict_and_persists_only_safe_authority_fields() -> None:
    thread_id, run_id, workspace_id, snapshot_id, lease_id = (uuid4() for _ in range(5))
    context = EffectiveRunContext(
        thread_id=thread_id,
        logical_run_id=run_id,
        web_access_enabled=False,
        workspace_id=workspace_id,
        workspace_binding_version=2,
        workspace_snapshot_id=snapshot_id,
        workspace_run_lease_id=lease_id,
        sandbox_generation=3,
        permission_profile="auto_review",
        permission_profile_revision=7,
        reviewer_route="automatic",
    )

    assert context.storage_value() == {
        "schemaVersion": 3,
        "webAccessEnabled": False,
        "threadId": str(thread_id),
        "logicalRunId": str(run_id),
        "workspaceId": str(workspace_id),
        "workspaceBindingVersion": 2,
        "workspaceTaskId": None,
        "workspaceOverlayVersion": None,
        "workspaceSnapshotId": str(snapshot_id),
        "workspaceRunLeaseId": str(lease_id),
        "sandboxGeneration": 3,
        "sandboxNetworkMode": "offline",
        "permissionProfile": "auto_review",
        "permissionProfileRevision": 7,
        "reviewerRoute": "automatic",
    }
    assert "sandboxId" not in context.storage_value()
    assert reviewer_route_for_profile("ask_user") == "human"
    assert reviewer_route_for_profile("auto_review") == "automatic"
    assert reviewer_route_for_profile("full_access") == "none"


@pytest.mark.asyncio
async def test_admission_precedes_resolution_and_session_open_and_releases_ticket(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    composition = create_application_permission_profile_composition()
    store = InMemoryStore(_profile().storage_value())
    events: list[str] = []
    thread_id, run_id, workspace_id = uuid4(), uuid4(), uuid4()
    logical_id = uuid4()

    class OpenedSession:
        lease = SimpleNamespace(lease_id=uuid4())
        snapshot = SimpleNamespace(snapshot_id=uuid4())
        managed = SimpleNamespace(
            record=SimpleNamespace(
                generation=2,
                network_mode="offline",
                permission_profile_revision=7,
            ),
            sandbox=object(),
        )

        async def __aenter__(self) -> OpenedSession:
            return self

        async def __aexit__(self, *_args: object) -> bool:
            return False

    session = OpenedSession()

    class Resolver:
        def __init__(self, *_args: object) -> None:
            events.append("resolver-created")

        async def resolve(self, received_thread_id: object) -> object:
            assert received_thread_id == thread_id
            events.append("resolve")
            return SimpleNamespace(
                binding=SimpleNamespace(
                    workspace_id=workspace_id, workspace_binding_version=3
                )
            )

    class Session:
        calls: list[dict[str, object]] = []

        @classmethod
        async def open_task(cls, **kwargs: object) -> object:
            events.append("session-open")
            cls.calls.append(kwargs)
            return session

    monkeypatch.setattr(
        agent_module,
        "get_application_permission_profile_composition",
        lambda: composition,
    )
    monkeypatch.setattr(
        agent_module, "load_api_server_environment", lambda _env: object()
    )
    monkeypatch.setattr(
        agent_module, "load_workspace_control_environment", lambda _env: object()
    )
    monkeypatch.setattr(
        agent_module,
        "load_permission_profile_control_environment",
        lambda _env: object(),
    )
    monkeypatch.setattr(
        agent_module,
        "ApprovalStateClient",
        lambda _environment: SimpleNamespace(
            read_pending=lambda _thread_id: _no_pending()
        ),
    )
    monkeypatch.setattr(
        agent_module, "ApiServerWorkspaceClient", lambda _environment: object()
    )
    monkeypatch.setattr(
        agent_module, "AgentRuntimeThreadClient", lambda _environment: object()
    )
    monkeypatch.setattr(agent_module, "WorkspaceRuntimeResolver", Resolver)
    monkeypatch.setattr(
        agent_module, "WorkspaceSandboxLifecycle", lambda **_kwargs: object()
    )
    monkeypatch.setattr(agent_module, "WorkspaceSynchronizer", lambda _api: object())
    monkeypatch.setattr(agent_module, "WorkspaceExecutionSession", Session)
    runtime = SimpleNamespace(store=store)
    config = {"configurable": {"thread_id": str(thread_id), "run_id": str(run_id)}}
    monkeypatch.setattr(agent_module, "resolve_logical_scope", lambda *_: SimpleNamespace(
        logical_run_id=logical_id, reference="ps_" + "1" * 32, web_access_enabled=True, permission_profile=_profile()))

    async with agent_module.open_workspace_execution(
        config=config, runtime=runtime
    ) as execution:
        assert execution.session.started is False
        assert execution.effective_run_context.logical_run_id == logical_id != run_id
        assert execution.effective_run_context.web_access_enabled is True
        assert execution.effective_run_context.plugin_scope_ref == "ps_" + "1" * 32
        assert execution.effective_run_context.permission_profile_revision == 7
        assert events == ["resolver-created", "resolve"]
        updated = await composition.service(PermissionProfileRepository(store)).update(
            "full_access", 7
        )
        assert updated.profile == "full_access"
        assert execution.effective_run_context.permission_profile == "ask_user"
        assert execution.effective_run_context.permission_profile_revision == 7
        assert await execution.session.ensure_workspace() is session
        assert execution.session.effective_run_context.logical_run_id == logical_id
        assert execution.session.effective_run_context.plugin_scope_ref == "ps_" + "1" * 32

    assert events == ["resolver-created", "resolve", "session-open"]
    assert len(Session.calls) == 1
    assert {
        key: value for key, value in Session.calls[0].items() if key != "timing"
    } | {
        "api": None,
        "lifecycle": None,
        "synchronizer": None,
    } == {
        "api": None,
        "lifecycle": None,
        "synchronizer": None,
        "workspace_id": workspace_id,
        "thread_id": thread_id,
        "run_id": run_id,
        "logical_run_id": logical_id,
        "workspace_binding_version": 3,
        "network_mode": "offline",
        "permission_profile_revision": 7,
    }
    assert callable(getattr(Session.calls[0]["timing"], "mark", None))


@pytest.mark.asyncio
async def test_full_access_creates_an_online_generation_after_admission(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    composition = create_application_permission_profile_composition()
    store = InMemoryStore(_profile("full_access").storage_value())
    calls: list[str] = []
    thread_id, run_id, workspace_id = uuid4(), uuid4(), uuid4()

    class Resolver:
        def __init__(self, *_args: object) -> None:
            calls.append("resolver-created")

        async def resolve(self, received_thread_id: object) -> object:
            assert received_thread_id == thread_id
            calls.append("resolve")
            return SimpleNamespace(
                binding=SimpleNamespace(
                    workspace_id=workspace_id, workspace_binding_version=1
                )
            )

    class Session:
        calls: list[dict[str, object]] = []
        lease = SimpleNamespace(lease_id=uuid4())
        snapshot = SimpleNamespace(snapshot_id=uuid4())
        managed = SimpleNamespace(
            record=SimpleNamespace(
                generation=1,
                network_mode="online",
                permission_profile_revision=7,
            ),
            sandbox=object(),
        )

        @classmethod
        async def open(cls, **kwargs: object) -> object:
            cls.calls.append(kwargs)
            return cls()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args: object) -> bool:
            return False

    monkeypatch.setattr(
        agent_module,
        "get_application_permission_profile_composition",
        lambda: composition,
    )
    monkeypatch.setattr(
        agent_module, "load_api_server_environment", lambda _env: object()
    )
    monkeypatch.setattr(
        agent_module, "load_workspace_control_environment", lambda _env: object()
    )
    monkeypatch.setattr(
        agent_module,
        "load_permission_profile_control_environment",
        lambda _env: object(),
    )
    monkeypatch.setattr(
        agent_module,
        "ApprovalStateClient",
        lambda _environment: SimpleNamespace(
            read_pending=lambda _thread_id: _no_pending()
        ),
    )
    monkeypatch.setattr(
        agent_module, "ApiServerWorkspaceClient", lambda _environment: object()
    )
    monkeypatch.setattr(
        agent_module, "AgentRuntimeThreadClient", lambda _environment: object()
    )
    monkeypatch.setattr(agent_module, "WorkspaceRuntimeResolver", Resolver)
    monkeypatch.setattr(
        agent_module, "WorkspaceSandboxLifecycle", lambda **_kwargs: object()
    )
    monkeypatch.setattr(agent_module, "WorkspaceSynchronizer", lambda _api: object())
    monkeypatch.setattr(agent_module, "WorkspaceExecutionSession", Session)
    runtime = SimpleNamespace(store=store)
    config = {"configurable": {"thread_id": str(thread_id), "run_id": str(run_id)}}
    monkeypatch.setattr(agent_module, "resolve_logical_scope", lambda *_: SimpleNamespace(
        logical_run_id=run_id, reference="ps_" + "2" * 32, web_access_enabled=False, permission_profile=_profile(profile="full_access")))

    async with agent_module.open_workspace_execution(
        config=config, runtime=runtime
    ) as execution:
        assert execution.effective_run_context.sandbox_network_mode == "online"
        assert execution.effective_run_context.permission_profile == "full_access"
        assert execution.session.started is False
        assert Session.calls == []

    assert calls == ["resolver-created", "resolve"]
    assert Session.calls == []


async def _no_pending() -> None:
    return None


@pytest.fixture
async def web_scope_owner(monkeypatch):
    import importlib
    from contextlib import asynccontextmanager
    from app.agent.plugin_runtime.composition import PluginRuntimeComposition
    import app.agent.plugin_runtime.run_scope as scopes
    auth_module = importlib.import_module("app.security.auth")
    composition = PluginRuntimeComposition()

    @asynccontextmanager
    async def capture(thread_id, logical_run_id, *, scope_ref):
        await composition.registry.acquire_scope(SimpleNamespace(
            reference=scope_ref, thread_id=thread_id, _plugins=(),
        ))
        yield scopes.CapturedScopeInputs(())

    composition.capture_scope_inputs = capture
    monkeypatch.setattr(scopes, "get_plugin_runtime_composition", lambda: composition)
    monkeypatch.setattr(scopes, "get_skill_runtime_registry", lambda: SimpleNamespace(
        make_run_snapshot=lambda: SimpleNamespace(close=lambda: None),
    ))
    async def profile():
        return _profile()
    async def settle(_thread_id):
        return None
    monkeypatch.setattr(auth_module, "_capture_permission_profile", profile)
    monkeypatch.setattr(scopes, "settle_existing_scopes", settle)
    yield composition, scopes, auth_module
    for scope in tuple(composition.logical_scopes.values()):
        await scopes.release_logical_scope(scope.reference, scope.thread_id)


@pytest.mark.asyncio
async def test_logical_run_freezes_web_access_across_resume(web_scope_owner, monkeypatch):
    from app.agent.approval_state import ApprovalStateClient
    import app.workspace_runtime.environment as environment
    composition, scopes, auth_module = web_scope_owner
    thread_id, logical_id = uuid4(), uuid4()
    scope = await scopes.capture_logical_scope(thread_id, logical_id, web_access_enabled=True)
    retry = await scopes.capture_logical_scope(thread_id, logical_id, web_access_enabled=False)
    assert retry is scope
    effective = EffectiveRunContext(
        thread_id=thread_id, logical_run_id=logical_id, workspace_id=uuid4(),
        workspace_binding_version=1, permission_profile="ask_user", permission_profile_revision=7,
        reviewer_route="human", plugin_scope_ref=scope.reference, web_access_enabled=True,
    )
    async def pending(_self, _thread_id):
        return SimpleNamespace(effective_run_context=effective)
    monkeypatch.setattr(ApprovalStateClient, "read_pending", pending)
    monkeypatch.setattr(environment, "load_permission_profile_control_environment", lambda _: object())
    kwargs = {"config": {"configurable": {"web_access_enabled": False}},
        "context": {"web_access_enabled": False}, "command": {"resume": {}}}
    await auth_module._admit_plugin_scope(thread_id, kwargs, {})
    assert kwargs["config"]["configurable"][scopes.PLUGIN_SCOPE_KEY] == scope.reference
    assert scopes.resolve_logical_scope(scope.reference, thread_id).web_access_enabled is True
    effective = effective.model_copy(update={"web_access_enabled": False})
    with pytest.raises(scopes.PluginRuntimeError, match="scopeUnavailable"):
        await auth_module._admit_plugin_scope(thread_id, kwargs, {})


@pytest.mark.asyncio
async def test_new_logical_run_captures_latest_intent(web_scope_owner):
    composition, scopes, auth_module = web_scope_owner
    thread_id = uuid4()
    captured = []
    for enabled in (True, False):
        kwargs = {"config": {"configurable": {"web_access_enabled": enabled,
            "langgraph_request_id": "internal-key-is-not-public-context"}},
            "context": {"web_access_enabled": enabled, "model": "openai:gpt-6-luna"}}
        await auth_module._admit_plugin_scope(thread_id, kwargs, {})
        scope = scopes.resolve_logical_scope(kwargs["config"]["configurable"][scopes.PLUGIN_SCOPE_KEY], thread_id)
        captured.append(scope)
        assert scope.web_access_enabled is enabled
    assert captured[0].logical_run_id != captured[1].logical_run_id
    assert captured[0].web_access_enabled is True


def test_effective_context_rejects_old_private_schema_and_requires_strict_intent():
    from pydantic import ValidationError
    value = dict(thread_id=uuid4(), logical_run_id=uuid4(), workspace_id=uuid4(),
        workspace_binding_version=1, permission_profile="ask_user", permission_profile_revision=1,
        reviewer_route="human")
    with pytest.raises(ValidationError):
        EffectiveRunContext(**value)
    for change in ({"schemaVersion": 2, "webAccessEnabled": False},
                   {"webAccessEnabled": "true"}, {"webAccessEnabled": 1},
                   {"web_search_enabled": True, "webAccessEnabled": False}):
        with pytest.raises(ValidationError):
            EffectiveRunContext.model_validate(value | change)


@pytest.mark.asyncio
@pytest.mark.parametrize("value", [
    {"web_access_enabled": "true"}, {"web_access_enabled": 1}, {"web_search_enabled": True},
    {"effective_run_context": {}}, {"permission_profile": "full_access"},
])
async def test_admission_rejects_invalid_public_intent_before_capturing_scope(web_scope_owner, value):
    composition, _scopes, auth_module = web_scope_owner
    with pytest.raises(ValueError, match="INVALID_RUNTIME_CONTEXT"):
        await auth_module._admit_plugin_scope(uuid4(), {"config": {}, "context": value}, {})
    assert composition.logical_scopes == {}


@pytest.mark.asyncio
async def test_sdk_configurable_intent_is_validated_without_internal_keys(web_scope_owner):
    _composition, scopes, auth_module = web_scope_owner
    thread_id = uuid4()
    for public, expected in (({}, False), ({"web_access_enabled": True}, True)):
        kwargs = {"config": {"configurable": public | {"langgraph_request_id": "internal"}}}
        await auth_module._admit_plugin_scope(thread_id, kwargs, {})
        scope = scopes.resolve_logical_scope(kwargs["config"]["configurable"][scopes.PLUGIN_SCOPE_KEY], thread_id)
        assert scope.web_access_enabled is expected


@pytest.mark.asyncio
async def test_workspace_resume_uses_checkpoint_intent_and_requires_matching_scope(monkeypatch):
    from app.agent.plugin_runtime.registry import PluginRuntimeError
    context = EffectiveRunContext(
        thread_id=uuid4(), logical_run_id=uuid4(), workspace_id=uuid4(),
        workspace_binding_version=1, permission_profile="ask_user", permission_profile_revision=7,
        reviewer_route="human", plugin_scope_ref="ps_" + "a" * 32, web_access_enabled=True,
    )
    scope = SimpleNamespace(reference=context.plugin_scope_ref, logical_run_id=context.logical_run_id,
        web_access_enabled=True)
    async def pending(_thread):
        return SimpleNamespace(effective_run_context=context)
    class ResumeResolver:
        def __init__(self, **_kwargs):
            pass
        async def resolve(self, **_kwargs):
            return SimpleNamespace(effective_run_context=context, draft_reference=None)
    for name in ("load_api_server_environment", "load_workspace_control_environment", "load_permission_profile_control_environment"):
        monkeypatch.setattr(agent_module, name, lambda _: object())
    monkeypatch.setattr(agent_module, "ApiServerWorkspaceClient", lambda _: object())
    monkeypatch.setattr(agent_module, "AgentRuntimeThreadClient", lambda _: object())
    monkeypatch.setattr(agent_module, "WorkspaceRuntimeResolver", lambda *_: object())
    monkeypatch.setattr(agent_module, "WorkspaceSynchronizer", lambda _: object())
    monkeypatch.setattr(agent_module, "ApprovalStateClient", lambda _: SimpleNamespace(read_pending=pending))
    monkeypatch.setattr(agent_module, "ApprovalResumeResolver", ResumeResolver)
    monkeypatch.setattr(agent_module, "resolve_logical_scope", lambda *_: scope)
    config = {"configurable": {"thread_id": str(context.thread_id), "run_id": str(uuid4()), "web_access_enabled": False}}
    async with agent_module.open_workspace_execution(config=config, runtime=SimpleNamespace(store=InMemoryStore())) as execution:
        assert execution.effective_run_context is context
        assert execution.effective_run_context.web_access_enabled is True
        assert execution.session.started is False
    scope.web_access_enabled = False
    with pytest.raises(PluginRuntimeError, match="scopeUnavailable"):
        async with agent_module.open_workspace_execution(config=config, runtime=SimpleNamespace(store=InMemoryStore())):
            pytest.fail("mismatching intent must never open an execution")


@pytest.mark.asyncio
@pytest.mark.parametrize("cancel_duplicate", [False, True])
async def test_concurrent_logical_scope_capture_keeps_first_intent_and_closes_duplicate(web_scope_owner, monkeypatch, cancel_duplicate):
    import asyncio
    from contextlib import asynccontextmanager
    composition, scopes, _auth = web_scope_owner
    previous_capture = composition.capture_scope_inputs
    entered = [asyncio.Event(), asyncio.Event()]
    released = [asyncio.Event(), asyncio.Event()]
    calls = []
    closed = []

    @asynccontextmanager
    async def capture(*args, **kwargs):
        index = len(calls)
        calls.append(kwargs["scope_ref"])
        async with previous_capture(*args, **kwargs) as inputs:
            entered[index].set()
            await released[index].wait()
            yield inputs

    monkeypatch.setattr(scopes, "get_skill_runtime_registry", lambda: SimpleNamespace(
        make_run_snapshot=lambda: SimpleNamespace(close=lambda: closed.append("closed")),
    ))
    composition.capture_scope_inputs = capture
    closing = asyncio.Event()
    finish_cleanup = asyncio.Event()
    original_close = composition.registry.close_scope
    async def close(reference):
        if cancel_duplicate and reference == calls[1]:
            closing.set()
            await finish_cleanup.wait()
        await original_close(reference)
    monkeypatch.setattr(composition.registry, "close_scope", close)
    thread_id, logical_id = uuid4(), uuid4()
    first = asyncio.create_task(scopes.capture_logical_scope(thread_id, logical_id, web_access_enabled=True))
    await entered[0].wait()
    second = asyncio.create_task(scopes.capture_logical_scope(thread_id, logical_id, web_access_enabled=False))
    await entered[1].wait()
    released[0].set()
    admitted = await first
    released[1].set()
    if cancel_duplicate:
        await closing.wait()
        second.cancel()
        finish_cleanup.set()
        with pytest.raises(asyncio.CancelledError):
            await second
    else:
        assert await second is admitted
    assert admitted.web_access_enabled is True
    assert list(composition.logical_scopes) == [admitted.reference]
    assert closed == ["closed"]
