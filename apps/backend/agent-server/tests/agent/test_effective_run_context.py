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
        "schemaVersion": 2,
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
        logical_run_id=logical_id, reference="ps_" + "1" * 32, permission_profile=_profile()))

    async with agent_module.open_workspace_execution(
        config=config, runtime=runtime
    ) as execution:
        assert execution.session.started is False
        assert execution.effective_run_context.logical_run_id == logical_id != run_id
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
        logical_run_id=run_id, reference="ps_" + "2" * 32, permission_profile=_profile(profile="full_access")))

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
