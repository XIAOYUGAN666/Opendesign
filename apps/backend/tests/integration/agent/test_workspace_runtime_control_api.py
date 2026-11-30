from __future__ import annotations

import os
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import UUID

import pytest
from starlette.testclient import TestClient

from src.interfaces.langgraph.routes import workspace_runtime
from src.interfaces.langgraph.app import app
from src.agent.workspace.api_server_client import UnresolvedWorkspaceLease


@pytest.fixture(autouse=True)
def _agent_server_runtime_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_SERVER_STATE_DIR", str(tmp_path / ".langgraph_api"))
    monkeypatch.setenv("API_SERVER_URL", "http://127.0.0.1:8124")
    monkeypatch.setenv("API_SERVER_AGENT_TOKEN", "api-token")
    monkeypatch.setenv("AGENT_SERVER_URL", "http://127.0.0.1:8123")
    monkeypatch.setenv("AGENT_SERVER_RUNTIME_TOKEN", "runtime-token")


def test_control_api_fixture_never_uses_development_state(tmp_path):
    assert os.environ.get("AGENT_SERVER_STATE_DIR") == str(tmp_path / ".langgraph_api")


class FakeControlApi:
    def __init__(self, leases: tuple[UnresolvedWorkspaceLease, ...] = ()) -> None:
        self.leases = leases
        self.calls: list[tuple[str, UUID | None]] = []

    async def list_unresolved_workspace_run_leases(
        self, *, workspace_id=None, thread_id=None
    ):
        del thread_id
        self.calls.append(("unresolved", workspace_id))
        return self.leases

    async def export_workspace_changeset(self, changeset_id: UUID):
        self.calls.append(("export", changeset_id))
        return b"safe-archive", "workspace-changes.zip"

    async def abandon_workspace_changeset(self, changeset_id: UUID):
        self.calls.append(("abandon", changeset_id))

    async def recover_workspace_changeset(self, changeset_id: UUID):
        self.calls.append(("recover", changeset_id))


class FakeRecoveryService:
    def __init__(self, inspection=None) -> None:
        self.inspection = inspection or SimpleNamespace(
            reason=None, lease=None, record=None
        )
        self.calls: list[tuple[str, UUID | None, int | None, UUID | None]] = []

    async def reconcile(self) -> None:
        self.calls.append(("reconcile", None, None, None))

    async def inspect(
        self, workspace_id: UUID, binding_version: int, thread_id: UUID | None = None
    ):
        self.calls.append(("inspect", workspace_id, binding_version, thread_id))
        return self.inspection

    async def recover(self, workspace_id: UUID, binding_version: int) -> None:
        self.calls.append(("recover-session", workspace_id, binding_version, None))

    async def cleanup(self, workspace_id: UUID) -> None:
        self.calls.append(("cleanup-session", workspace_id, None, None))

    async def abandon(self, workspace_id: UUID, binding_version: int) -> None:
        self.calls.append(("abandon-session", workspace_id, binding_version, None))


def _install_recovery_service(monkeypatch, service: FakeRecoveryService) -> None:
    @asynccontextmanager
    async def recovery_service():
        yield service

    monkeypatch.setattr(workspace_runtime, "_recovery_service", recovery_service)


def _lease(
    *, workspace_id: UUID, changeset_id: UUID | None = None, state: str = "active"
):
    return UnresolvedWorkspaceLease.model_validate(
        {
            "schemaVersion": 1,
            "leaseId": "22222222-2222-2222-2222-222222222222",
            "workspaceId": str(workspace_id),
            "threadId": "33333333-3333-3333-3333-333333333333",
            "workspaceBindingVersion": 1,
            "state": state,
            "heartbeatDeadline": None,
            "snapshotId": "55555555-5555-4555-8555-555555555555",
            "sandboxGeneration": 1,
            "changeSetId": str(changeset_id) if changeset_id is not None else None,
            "changeSetState": "conflicted" if changeset_id is not None else None,
        }
    )


def test_runtime_reconcile_requires_the_runtime_principal_and_does_not_auto_mutate(
    monkeypatch,
) -> None:
    monkeypatch.setenv("AGENT_SERVER_RUNTIME_TOKEN", "runtime-token")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")
    recovery = FakeRecoveryService()
    _install_recovery_service(monkeypatch, recovery)
    with TestClient(app) as client:
        assert client.post("/workspace-runtime/reconcile").status_code == 403
        assert (
            client.post(
                "/workspace-runtime/reconcile",
                headers={"authorization": "Bearer ui-token"},
            ).status_code
            == 403
        )
        accepted = client.post(
            "/workspace-runtime/reconcile",
            headers={"authorization": "Bearer runtime-token"},
            json={"schemaVersion": 1},
        )
    assert accepted.status_code == 204
    assert recovery.calls == [("reconcile", None, None, None)]


def test_readiness_allows_binding_only_chat_without_e2b_or_thread_lookup(
    monkeypatch,
) -> None:
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")
    monkeypatch.delenv("E2B_API_KEY", raising=False)
    workspace_id = "11111111-1111-1111-1111-111111111111"
    async def get_binding(workspace_id: UUID, binding_version: int):
        return SimpleNamespace(
            workspace_id=workspace_id, workspace_binding_version=binding_version
        )

    monkeypatch.setattr(workspace_runtime, "get_runtime_binding", get_binding)
    with TestClient(app) as client:
        denied = client.get(
            f"/workspace-runtime/workspaces/{workspace_id}/readiness?bindingVersion=1"
        )
        accepted = client.get(
            f"/workspace-runtime/workspaces/{workspace_id}/readiness?bindingVersion=1",
            headers={"authorization": "Bearer ui-token"},
        )
    assert denied.status_code == 403
    assert accepted.status_code == 200
    assert accepted.json() == {
        "schemaVersion": 1,
        "workspaceId": workspace_id,
        "workspaceBindingVersion": 1,
        "ready": True,
        "reason": None,
        "occupiedThreadId": None,
        "changeSetId": None,
        "expiresAt": None,
    }


def test_ui_changeset_routes_check_workspace_association_before_proxying(
    monkeypatch,
) -> None:
    workspace_id = UUID("11111111-1111-1111-1111-111111111111")
    changeset_id = UUID("44444444-4444-4444-4444-444444444444")
    api = FakeControlApi((_lease(workspace_id=workspace_id, changeset_id=changeset_id),))
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")
    monkeypatch.setattr(workspace_runtime, "_api_client", lambda: api)
    root = f"/workspace-runtime/workspaces/{workspace_id}/changesets/{changeset_id}"

    with TestClient(app) as client:
        denied = client.post(f"{root}/abandon")
        exported = client.get(
            f"{root}/export", headers={"authorization": "Bearer ui-token"}
        )
        abandoned = client.post(
            f"{root}/abandon", headers={"authorization": "Bearer ui-token"}
        )
        recovered = client.post(
            f"{root}/recover", headers={"authorization": "Bearer ui-token"}
        )

    assert denied.status_code == 403
    assert exported.status_code == 200
    assert (
        exported.headers["content-disposition"]
        == 'attachment; filename="workspace-changes.zip"'
    )
    assert exported.content == b"safe-archive"
    assert abandoned.status_code == 204
    assert recovered.status_code == 204
    assert ("export", changeset_id) in api.calls
    assert ("abandon", changeset_id) in api.calls
    assert ("recover", changeset_id) in api.calls


def test_readiness_maps_conflicted_changeset_without_a_provider_call(
    monkeypatch,
) -> None:
    workspace_id = UUID("11111111-1111-1111-1111-111111111111")
    changeset_id = UUID("44444444-4444-4444-4444-444444444444")
    api = FakeControlApi((_lease(workspace_id=workspace_id, changeset_id=changeset_id),))
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")
    thread_id = UUID("33333333-3333-4333-8333-333333333333")
    recovery = FakeRecoveryService(
        SimpleNamespace(
            reason="WORKSPACE_SYNC_CONFLICT",
            lease=api.leases[0],
            record=None,
        )
    )
    _install_recovery_service(monkeypatch, recovery)

    async def get_binding(workspace_id: UUID, binding_version: int):
        assert workspace_id == UUID("11111111-1111-1111-1111-111111111111")
        assert binding_version == 1
        return SimpleNamespace(
            workspace_id=workspace_id, workspace_binding_version=binding_version
        )

    monkeypatch.setattr(workspace_runtime, "get_runtime_binding", get_binding)
    class FakeThreadClient:
        def __init__(self, environment):
            del environment

        async def get_workspace_thread(self, requested_thread_id: UUID):
            assert requested_thread_id == thread_id
            return SimpleNamespace(
                thread_id=thread_id,
                metadata=SimpleNamespace(
                    workspace_id=workspace_id, workspace_binding_version=1
                ),
            )

    monkeypatch.setattr(workspace_runtime, "AgentRuntimeThreadClient", FakeThreadClient)
    with TestClient(app) as client:
        response = client.get(
            f"/workspace-runtime/workspaces/{workspace_id}/readiness?bindingVersion=1&threadId={thread_id}",
            headers={"authorization": "Bearer ui-token"},
        )

    assert response.status_code == 200
    assert response.json()["reason"] == "WORKSPACE_SYNC_CONFLICT"
    assert response.json()["changeSetId"] == str(changeset_id)
    assert response.json()["ready"] is False
    assert recovery.calls == [("inspect", workspace_id, 1, thread_id)]


def test_other_threads_internal_sandbox_state_does_not_enter_readiness(
    monkeypatch,
) -> None:
    workspace_id = UUID("11111111-1111-1111-1111-111111111111")
    selected_thread_id = UUID("33333333-3333-4333-8333-333333333333")
    other_thread_id = UUID("66666666-6666-4666-8666-666666666666")
    lease = _lease(workspace_id=workspace_id)
    lease = lease.model_copy(update={"thread_id": other_thread_id})
    recovery = FakeRecoveryService(
        SimpleNamespace(reason="SANDBOX_CLEANUP_REQUIRED", lease=lease, record=None)
    )
    _install_recovery_service(monkeypatch, recovery)
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")

    async def get_binding(workspace_id: UUID, binding_version: int):
        return SimpleNamespace(
            workspace_id=workspace_id, workspace_binding_version=binding_version
        )

    monkeypatch.setattr(workspace_runtime, "get_runtime_binding", get_binding)

    class FakeThreadClient:
        def __init__(self, environment):
            del environment

        async def get_workspace_thread(self, requested_thread_id: UUID):
            return SimpleNamespace(
                thread_id=requested_thread_id,
                metadata=SimpleNamespace(
                    workspace_id=workspace_id, workspace_binding_version=1
                ),
            )

    monkeypatch.setattr(workspace_runtime, "AgentRuntimeThreadClient", FakeThreadClient)
    with TestClient(app) as client:
        response = client.get(
            f"/workspace-runtime/workspaces/{workspace_id}/readiness?bindingVersion=1&threadId={selected_thread_id}",
            headers={"authorization": "Bearer ui-token"},
        )

    assert response.status_code == 200
    assert response.json()["ready"] is True
    assert response.json()["reason"] is None
    assert response.json()["occupiedThreadId"] is None
    assert response.json()["changeSetId"] is None
    assert "private-orphan-id" not in response.text
    assert "C:\\" not in response.text
    assert recovery.calls == [("inspect", workspace_id, 1, selected_thread_id)]


def test_readiness_rejects_thread_with_different_immutable_workspace_binding(
    monkeypatch,
) -> None:
    workspace_id = UUID("11111111-1111-1111-1111-111111111111")
    thread_id = UUID("33333333-3333-4333-8333-333333333333")
    recovery = FakeRecoveryService()
    _install_recovery_service(monkeypatch, recovery)
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")

    async def get_binding(workspace_id: UUID, binding_version: int):
        return SimpleNamespace(
            workspace_id=workspace_id, workspace_binding_version=binding_version
        )

    monkeypatch.setattr(workspace_runtime, "get_runtime_binding", get_binding)

    class FakeThreadClient:
        def __init__(self, environment):
            del environment

        async def get_workspace_thread(self, requested_thread_id: UUID):
            return SimpleNamespace(
                thread_id=requested_thread_id,
                metadata=SimpleNamespace(
                    workspace_id=UUID("77777777-7777-4777-8777-777777777777"),
                    workspace_binding_version=1,
                ),
            )

    monkeypatch.setattr(workspace_runtime, "AgentRuntimeThreadClient", FakeThreadClient)
    with TestClient(app) as client:
        response = client.get(
            f"/workspace-runtime/workspaces/{workspace_id}/readiness?bindingVersion=1&threadId={thread_id}",
            headers={"authorization": "Bearer ui-token"},
        )

    assert response.status_code == 200
    assert response.json()["reason"] == "WORKSPACE_BINDING_CHANGED"
    assert recovery.calls == []


def test_ui_session_management_routes_are_not_exposed(monkeypatch) -> None:
    workspace_id = UUID("11111111-1111-1111-1111-111111111111")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")
    root = f"/workspace-runtime/workspaces/{workspace_id}/session"

    with TestClient(app) as client:
        responses = [
            client.post(
                f"{root}/{action}?bindingVersion=1",
                headers={"authorization": "Bearer ui-token"},
            )
            for action in ("recover", "cleanup", "abandon")
        ]

    assert [response.status_code for response in responses] == [404, 404, 404]
