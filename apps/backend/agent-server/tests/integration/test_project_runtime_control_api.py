from __future__ import annotations

from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import UUID

from starlette.testclient import TestClient

from app.control_api import project_runtime
from app.control_api.app import app
from app.project_runtime.api_server_client import UnresolvedWorkspaceLease


class FakeControlApi:
    def __init__(self, leases: tuple[UnresolvedWorkspaceLease, ...] = ()) -> None:
        self.leases = leases
        self.calls: list[tuple[str, UUID | None]] = []

    async def list_unresolved_workspace_run_leases(
        self, *, project_id=None, thread_id=None
    ):
        del thread_id
        self.calls.append(("unresolved", project_id))
        return self.leases

    async def export_workspace_changeset(self, changeset_id: UUID):
        self.calls.append(("export", changeset_id))
        return b"safe-archive", "project-changes.zip"

    async def abandon_workspace_changeset(self, changeset_id: UUID):
        self.calls.append(("abandon", changeset_id))

    async def recover_workspace_changeset(self, changeset_id: UUID):
        self.calls.append(("recover", changeset_id))


class FakeRecoveryService:
    def __init__(self, inspection=None) -> None:
        self.inspection = inspection or SimpleNamespace(
            reason=None, lease=None, record=None
        )
        self.calls: list[tuple[str, UUID | None, int | None]] = []

    async def reconcile(self) -> None:
        self.calls.append(("reconcile", None, None))

    async def inspect(self, project_id: UUID, binding_version: int):
        self.calls.append(("inspect", project_id, binding_version))
        return self.inspection

    async def recover(self, project_id: UUID, binding_version: int) -> None:
        self.calls.append(("recover-session", project_id, binding_version))

    async def cleanup(self, project_id: UUID) -> None:
        self.calls.append(("cleanup-session", project_id, None))

    async def abandon(self, project_id: UUID, binding_version: int) -> None:
        self.calls.append(("abandon-session", project_id, binding_version))


def _install_recovery_service(monkeypatch, service: FakeRecoveryService) -> None:
    @asynccontextmanager
    async def recovery_service():
        yield service

    monkeypatch.setattr(project_runtime, "_recovery_service", recovery_service)


def _lease(
    *, project_id: UUID, changeset_id: UUID | None = None, state: str = "active"
):
    return UnresolvedWorkspaceLease.model_validate(
        {
            "schemaVersion": 1,
            "leaseId": "22222222-2222-2222-2222-222222222222",
            "projectId": str(project_id),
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
        assert client.post("/project-runtime/reconcile").status_code == 403
        assert (
            client.post(
                "/project-runtime/reconcile",
                headers={"authorization": "Bearer ui-token"},
            ).status_code
            == 403
        )
        accepted = client.post(
            "/project-runtime/reconcile",
            headers={"authorization": "Bearer runtime-token"},
            json={"schemaVersion": 1},
        )
    assert accepted.status_code == 204
    assert recovery.calls == [("reconcile", None, None)]


def test_readiness_reports_missing_e2b_before_any_provider_or_lease_work(
    monkeypatch,
) -> None:
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")
    monkeypatch.delenv("E2B_API_KEY", raising=False)
    project_id = "11111111-1111-1111-1111-111111111111"
    with TestClient(app) as client:
        denied = client.get(
            f"/project-runtime/projects/{project_id}/readiness?bindingVersion=1"
        )
        accepted = client.get(
            f"/project-runtime/projects/{project_id}/readiness?bindingVersion=1",
            headers={"authorization": "Bearer ui-token"},
        )
    assert denied.status_code == 403
    assert accepted.status_code == 200
    assert accepted.json()["reason"] == "E2B_CREDENTIAL_MISSING"


def test_ui_changeset_routes_check_project_association_before_proxying(
    monkeypatch,
) -> None:
    project_id = UUID("11111111-1111-1111-1111-111111111111")
    changeset_id = UUID("44444444-4444-4444-4444-444444444444")
    api = FakeControlApi((_lease(project_id=project_id, changeset_id=changeset_id),))
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")
    monkeypatch.setattr(project_runtime, "_api_client", lambda: api)
    root = f"/project-runtime/projects/{project_id}/changesets/{changeset_id}"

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
        == 'attachment; filename="project-changes.zip"'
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
    project_id = UUID("11111111-1111-1111-1111-111111111111")
    changeset_id = UUID("44444444-4444-4444-4444-444444444444")
    api = FakeControlApi((_lease(project_id=project_id, changeset_id=changeset_id),))
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")
    monkeypatch.setenv("E2B_API_KEY", "test-key")
    recovery = FakeRecoveryService(
        SimpleNamespace(
            reason="WORKSPACE_SYNC_CONFLICT",
            lease=api.leases[0],
            record=None,
        )
    )
    _install_recovery_service(monkeypatch, recovery)

    async def get_binding(project_id: UUID, binding_version: int):
        assert project_id == UUID("11111111-1111-1111-1111-111111111111")
        assert binding_version == 1
        return SimpleNamespace(
            project_id=project_id, workspace_binding_version=binding_version
        )

    monkeypatch.setattr(project_runtime, "get_runtime_binding", get_binding)
    with TestClient(app) as client:
        response = client.get(
            f"/project-runtime/projects/{project_id}/readiness?bindingVersion=1",
            headers={"authorization": "Bearer ui-token"},
        )

    assert response.status_code == 200
    assert response.json()["reason"] == "WORKSPACE_SYNC_CONFLICT"
    assert response.json()["changeSetId"] == str(changeset_id)
    assert response.json()["ready"] is False


def test_ui_session_routes_are_explicit_and_binding_scoped(monkeypatch) -> None:
    project_id = UUID("11111111-1111-1111-1111-111111111111")
    recovery = FakeRecoveryService()
    _install_recovery_service(monkeypatch, recovery)
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")
    root = f"/project-runtime/projects/{project_id}/session"

    with TestClient(app) as client:
        denied = client.post(f"{root}/recover?bindingVersion=1")
        recovered = client.post(
            f"{root}/recover?bindingVersion=1",
            headers={"authorization": "Bearer ui-token"},
        )
        cleaned = client.post(
            f"{root}/cleanup",
            headers={"authorization": "Bearer ui-token"},
        )
        abandoned = client.post(
            f"{root}/abandon?bindingVersion=1",
            headers={"authorization": "Bearer ui-token"},
        )

    assert denied.status_code == 403
    assert recovered.status_code == 204
    assert cleaned.status_code == 204
    assert abandoned.status_code == 204
    assert recovery.calls == [
        ("recover-session", project_id, 1),
        ("cleanup-session", project_id, None),
        ("abandon-session", project_id, 1),
    ]
