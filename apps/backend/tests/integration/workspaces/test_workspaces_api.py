from __future__ import annotations

import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import bindparam, create_engine, text
from sqlalchemy.exc import IntegrityError

from src.interfaces.api.app_factory import create_app
from src.infrastructure.config.settings import Settings

WORKSPACE_ROOT = Path(__file__).resolve().parents[3]


def _migration_app(postgres_url: str, tmp_path: Path, revision: str):
    app = create_app(_settings(postgres_url, tmp_path))
    if revision != "head":
        # These tests exercise a historical Workspace migration interval.
        # Check the real fixture database at that boundary on startup.
        async def check_fixture_revision() -> None:
            async with app.state.session_factory() as session:
                assert (
                    await session.scalar(text("SELECT version_num FROM alembic_version"))
                    == revision
                )

        app.state.database_health_check = check_fixture_revision
    return app


def _task_expiry(database_url: str, task_id: str):
    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            return connection.execute(
                text("SELECT expires_at FROM workspace_tasks WHERE id = :id"), {"id": UUID(task_id)}
            ).scalar_one()
    finally:
        engine.dispose()


@pytest.fixture(autouse=True)
def _clean_up_abandon_test_workspaces(
    request: pytest.FixtureRequest,
    postgres_url: str,
    tmp_path: Path,
) -> Iterator[None]:
    yield
    if "abandon" not in request.node.name or not (tmp_path / "workspaces").exists():
        return
    workspace_ids = [UUID(path.name) for path in (tmp_path / "workspaces").iterdir()]
    if not workspace_ids:
        return
    engine = create_engine(postgres_url)
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "DELETE FROM workspace_apply_journals WHERE changeset_id IN "
                    "(SELECT id FROM workspace_changesets WHERE workspace_id IN :ids)"
                ).bindparams(bindparam("ids", expanding=True)),
                {"ids": workspace_ids},
            )
            for table in (
                "workspace_changesets",
                "workspace_tasks",
                "workspace_run_leases",
                "workspace_snapshots",
                "workspace_bindings",
            ):
                connection.execute(
                    text(f"DELETE FROM {table} WHERE workspace_id IN :ids").bindparams(
                        bindparam("ids", expanding=True)
                    ),
                    {"ids": workspace_ids},
                )
            connection.execute(
                text("DELETE FROM workspaces WHERE id IN :ids").bindparams(
                    bindparam("ids", expanding=True)
                ),
                {"ids": workspace_ids},
            )
    finally:
        engine.dispose()


def _draft_fixture(client: TestClient, tmp_path: Path, workspace_id: str | None = None) -> dict:
    public = {"authorization": "Bearer public-token-for-integration-tests"}
    agent = {"authorization": "Bearer agent-token-for-integration-tests"}
    if workspace_id is None:
        workspace = client.post(
            "/api/v1/workspaces", headers=public, json={"kind": "managed", "name": "Abandon draft"}
        ).json()
        workspace_id = workspace["id"]
    root = tmp_path / "workspaces" / workspace_id / "workspace"
    (root / "applied.txt").write_bytes(b"already applied")
    thread_id, run_id, logical_run_id = str(uuid4()), str(uuid4()), str(uuid4())
    binding = {"threadId": thread_id, "workspaceBindingVersion": 1}
    task = client.post(
        f"/api/internal/v1/workspaces/{workspace_id}/workspace-tasks", headers=agent, json=binding
    ).json()
    lease = client.post(
        f"/api/internal/v1/workspaces/{workspace_id}/workspace-run-leases",
        headers=agent,
        json={**binding, "runId": run_id},
    ).json()
    task_url = f"/api/internal/v1/workspace-tasks/{task['taskId']}"
    lease_url = f"/api/internal/v1/workspace-run-leases/{lease['leaseId']}"
    assert (
        client.post(
            task_url + "/refresh", headers=agent, json={"leaseId": lease["leaseId"]}
        ).status_code
        == 200
    )
    stage_request = {
        "leaseId": lease["leaseId"],
        "expectedOverlayVersion": 0,
        "logicalRunId": logical_run_id,
        "interruptId": "approval-1",
        "operations": [
            {
                "clientOperationId": str(uuid4()),
                "kind": "add",
                "relativePath": "draft.txt",
                "resultSha256": sha256(b"draft").hexdigest(),
                "sizeBytes": 5,
            }
        ],
    }
    stage = client.post(task_url + "/overlay-stages", headers=agent, json=stage_request)
    assert stage.status_code == 201, stage.text
    stage_url = task_url + "/overlay-stages/" + stage.json()["stageId"]
    operation_id = stage.json()["operations"][0]["operationId"]
    assert (
        client.put(
            stage_url + "/contents/" + operation_id, headers=agent, content=b"draft"
        ).status_code
        == 200
    )
    return {
        "agent": agent,
        "task_url": task_url,
        "lease_url": lease_url,
        "stage_url": stage_url,
        "stage_request": stage_request,
        "root": root,
        "task_id": task["taskId"],
        "workspace_id": workspace_id,
        "request": {
            "logicalRunId": logical_run_id,
            "interruptId": "approval-1",
            "expectedOverlayVersion": 1,
        },
    }


def test_abandon_draft_is_exact_terminal_and_preserves_engineering_files(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    revision = "0011_task_overlay_stage_lease"
    command.upgrade(_migration_config(postgres_url), revision)
    app = _migration_app(postgres_url, tmp_path, revision)
    with TestClient(app) as client:
        draft = _draft_fixture(client, tmp_path)
        other = _draft_fixture(client, tmp_path, draft["workspace_id"])
        auth, url = draft["agent"], draft["task_url"]
        for item in (draft, other):
            assert client.post(item["stage_url"] + "/seal", headers=auth).status_code == 200
            assert client.post(item["lease_url"] + "/interrupt", headers=auth).status_code == 200
        task_before = client.get(url, headers=auth).json()
        other_task = client.get(other["task_url"], headers=auth).json()
        other_lease_before = client.get(other["lease_url"], headers=auth).json()
        expiry_before = _task_expiry(postgres_url, draft["task_id"])
        response = client.post(url + "/drafts/abandon", headers=auth, json=draft["request"])
        assert response.status_code == 200, response.text
        lease_after = client.get(draft["lease_url"], headers=auth).json()
        assert lease_after["state"] == "aborted"
        assert lease_after["heartbeatDeadline"] is None
        assert (
            client.get(
                "/api/internal/v1/workspace-run-leases/unresolved",
                headers=auth,
                params={"workspaceId": draft["workspace_id"], "threadId": task_before["threadId"]},
            ).json()
            == []
        )
        assert client.get(other["lease_url"], headers=auth).json() == other_lease_before
        assert [
            lease["leaseId"]
            for lease in client.get(
                "/api/internal/v1/workspace-run-leases/unresolved",
                headers=auth,
                params={"workspaceId": draft["workspace_id"], "threadId": other_task["threadId"]},
            ).json()
        ] == [other_lease_before["leaseId"]]
        assert response.json() == {
            "schemaVersion": 1,
            "taskId": draft["task_id"],
            "logicalRunId": draft["request"]["logicalRunId"],
            "interruptId": "approval-1",
            "overlayVersion": 1,
            "state": "abandoned",
            "cleanupComplete": True,
        }
        with pytest.raises(IntegrityError):
            command.downgrade(_migration_config(postgres_url), "0008_unify_workspace_identity")
        assert (
            client.post(url + "/drafts/abandon", headers=auth, json=draft["request"]).json()
            == response.json()
        )
        assert _task_expiry(postgres_url, draft["task_id"]) == expiry_before
        assert client.get(url, headers=auth).json()["overlayVersion"] == 2
        assert client.get(draft["lease_url"], headers=auth).json() == lease_after
        assert {
            item["relativePath"]
            for item in client.get(url + "/files", headers=auth).json()["items"]
        } == {"applied.txt"}
        assert (draft["root"] / "applied.txt").read_bytes() == b"already applied"
        assert not (draft["root"] / "draft.txt").exists()
        assert client.post(draft["stage_url"] + "/seal", headers=auth).status_code == 409
        assert (
            client.post(
                url + "/overlay-stages", headers=auth, json=draft["stage_request"]
            ).status_code
            == 409
        )


@pytest.mark.parametrize("case", ["unsealed", "active", "stale", "wrong-run", "wrong-interrupt"])
def test_abandon_draft_rejects_unsettled_or_inexact_requests(
    postgres_url: str,
    tmp_path: Path,
    case: str,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        draft = _draft_fixture(client, tmp_path)
        auth, url = draft["agent"], draft["task_url"]
        if case != "unsealed":
            assert client.post(draft["stage_url"] + "/seal", headers=auth).status_code == 200
        if case != "active":
            assert client.post(draft["lease_url"] + "/interrupt", headers=auth).status_code == 200
        payload = dict(draft["request"])
        if case == "stale":
            payload["expectedOverlayVersion"] = 2
        elif case == "wrong-run":
            payload["logicalRunId"] = str(uuid4())
        elif case == "wrong-interrupt":
            payload["interruptId"] = "another-approval"
        response = client.post(url + "/drafts/abandon", headers=auth, json=payload)
        assert response.status_code in {404, 409}, response.text
        # Exact sealed identity still resolves after the rejected operation.
        if case != "unsealed":
            reference = draft["request"]
            assert (
                client.get(
                    url + f"/drafts/{reference['logicalRunId']}/approval-1", headers=auth
                ).status_code
                == 200
            )


@pytest.mark.parametrize(
    "token", [None, "public-token-for-integration-tests", "tauri-token-for-integration-tests"]
)
def test_abandon_draft_is_agent_principal_only(
    postgres_url: str,
    tmp_path: Path,
    token: str | None,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        response = client.post(
            f"/api/internal/v1/workspace-tasks/{uuid4()}/drafts/abandon",
            headers={} if token is None else {"authorization": f"Bearer {token}"},
            json={
                "logicalRunId": str(uuid4()),
                "interruptId": "approval-1",
                "expectedOverlayVersion": 1,
            },
        )
        assert response.status_code == (401 if token is None else 403)


def test_abandon_cleanup_retry_keeps_new_overlay_and_other_thread(
    postgres_url: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from src.modules.workspaces.filesystem.blob_store import BlobStore, BlobStoreError

    command.upgrade(_migration_config(postgres_url), "head")
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        draft = _draft_fixture(client, tmp_path)
        other = _draft_fixture(client, tmp_path, draft["workspace_id"])
        auth, url = draft["agent"], draft["task_url"]
        for item in (draft, other):
            assert client.post(item["stage_url"] + "/seal", headers=auth).status_code == 200
            assert client.post(item["lease_url"] + "/interrupt", headers=auth).status_code == 200
        expiry_before_abandon = _task_expiry(postgres_url, draft["task_id"])
        original_delete = BlobStore.delete
        failures = 1

        def fail_once(store: BlobStore, key: str) -> None:
            nonlocal failures
            if failures:
                failures -= 1
                raise BlobStoreError("injected cleanup failure")
            original_delete(store, key)

        monkeypatch.setattr(BlobStore, "delete", fail_once)
        first = client.post(url + "/drafts/abandon", headers=auth, json=draft["request"])
        assert first.status_code == 200, first.text
        assert first.json()["cleanupComplete"] is False
        assert _task_expiry(postgres_url, draft["task_id"]) == expiry_before_abandon
        task_after = client.get(url, headers=auth).json()
        assert task_after["overlayVersion"] == 2
        assert client.get(draft["lease_url"], headers=auth).json()["state"] == "aborted"
        assert (
            client.post(
                draft["lease_url"] + "/heartbeat", headers=auth, json={"state": "active"}
            ).status_code
            == 409
        )
        new_run_id = str(uuid4())
        new_lease = client.post(
            f"/api/internal/v1/workspaces/{draft['workspace_id']}/workspace-run-leases",
            headers=auth,
            json={
                "threadId": task_after["threadId"],
                "runId": new_run_id,
                "workspaceBindingVersion": 1,
            },
        )
        assert new_lease.status_code == 201, new_lease.text
        assert (
            client.post(
                url + "/refresh", headers=auth, json={"leaseId": new_lease.json()["leaseId"]}
            ).status_code
            == 200
        )
        payload = {
            **draft["stage_request"],
            "leaseId": new_lease.json()["leaseId"],
            "logicalRunId": new_run_id,
            "expectedOverlayVersion": 2,
            "interruptId": "approval-new",
        }
        staged = client.post(url + "/overlay-stages", headers=auth, json=payload)
        assert staged.status_code == 201, staged.text
        new_stage_url = url + "/overlay-stages/" + staged.json()["stageId"]
        operation = staged.json()["operations"][0]["operationId"]
        assert (
            client.put(
                new_stage_url + "/contents/" + operation, headers=auth, content=b"draft"
            ).status_code
            == 200
        )
        assert client.post(new_stage_url + "/seal", headers=auth).status_code == 200
        expiry_before_retry = _task_expiry(postgres_url, draft["task_id"])
        retried = client.post(url + "/drafts/abandon", headers=auth, json=draft["request"])
        assert retried.status_code == 200, retried.text
        assert retried.json()["cleanupComplete"] is True
        assert retried.json()["overlayVersion"] == 1
        assert _task_expiry(postgres_url, draft["task_id"]) == expiry_before_retry
        assert client.get(url, headers=auth).json()["overlayVersion"] == 3
        assert client.get(draft["lease_url"], headers=auth).json()["state"] == "aborted"
        assert (
            client.get(
                "/api/internal/v1/workspace-run-leases/" + new_lease.json()["leaseId"],
                headers=auth,
            ).json()["state"]
            == "active"
        )
        for item in (draft, other):
            files = client.get(item["task_url"] + "/files", headers=auth).json()["items"]
            entry = next(row for row in files if row["relativePath"] == "draft.txt")
            assert (
                client.get(item["task_url"] + "/files/" + entry["entryId"], headers=auth).content
                == b"draft"
            )


@pytest.mark.parametrize("other_state", ["interrupted", "completed"])
def test_abandon_settles_only_exact_logical_run_lease(
    postgres_url: str,
    tmp_path: Path,
    other_state: str,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        draft = _draft_fixture(client, tmp_path)
        auth, url = draft["agent"], draft["task_url"]
        assert client.post(draft["stage_url"] + "/seal", headers=auth).status_code == 200
        assert client.post(draft["lease_url"] + "/interrupt", headers=auth).status_code == 200
        thread_id = client.get(url, headers=auth).json()["threadId"]
        other = client.post(
            f"/api/internal/v1/workspaces/{draft['workspace_id']}/workspace-run-leases",
            headers=auth,
            json={"threadId": thread_id, "runId": str(uuid4()), "workspaceBindingVersion": 1},
        )
        assert other.status_code == 201, other.text
        other_url = "/api/internal/v1/workspace-run-leases/" + other.json()["leaseId"]
        assert client.post(other_url + "/snapshots", headers=auth).status_code == 201
        if other_state == "completed":
            assert (
                client.post(
                    other_url + "/heartbeat",
                    headers=auth,
                    json={"state": "active", "sandboxGeneration": 1},
                ).status_code
                == 200
            )
        assert (
            client.post(
                other_url + ("/complete" if other_state == "completed" else "/interrupt"),
                headers=auth,
            ).status_code
            == 200
        )
        other_before = client.get(other_url, headers=auth).json()
        response = client.post(url + "/drafts/abandon", headers=auth, json=draft["request"])
        assert response.status_code == 200, response.text
        assert client.get(draft["lease_url"], headers=auth).json()["state"] == "aborted"
        assert client.get(other_url, headers=auth).json() == other_before
        unresolved = client.get(
            "/api/internal/v1/workspace-run-leases/unresolved",
            headers=auth,
            params={"workspaceId": draft["workspace_id"], "threadId": thread_id},
        )
        assert unresolved.status_code == 200
        assert [lease["leaseId"] for lease in unresolved.json()] == (
            [other.json()["leaseId"]] if other_state == "interrupted" else []
        )


def test_abandon_preserves_an_exact_already_completed_lease(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        draft = _draft_fixture(client, tmp_path)
        auth = draft["agent"]
        assert client.post(draft["stage_url"] + "/seal", headers=auth).status_code == 200
        assert (
            client.post(
                draft["lease_url"] + "/heartbeat",
                headers=auth,
                json={"state": "active", "sandboxGeneration": 1},
            ).status_code
            == 200
        )
        assert client.post(draft["lease_url"] + "/complete", headers=auth).status_code == 200
        before = client.get(draft["lease_url"], headers=auth).json()
        response = client.post(
            draft["task_url"] + "/drafts/abandon", headers=auth, json=draft["request"]
        )
        assert response.status_code == 200, response.text
        assert client.get(draft["lease_url"], headers=auth).json() == before
        assert before["state"] == "completed"


@pytest.mark.parametrize("lease_state", ["preparing", "staging", "applying", "recovery_required"])
def test_abandon_draft_refuses_unresolved_execution_states(
    postgres_url: str,
    tmp_path: Path,
    lease_state: str,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        draft = _draft_fixture(client, tmp_path)
        auth, url = draft["agent"], draft["task_url"]
        assert client.post(draft["stage_url"] + "/seal", headers=auth).status_code == 200
        engine = create_engine(postgres_url)
        try:
            with engine.begin() as connection:
                connection.execute(
                    text("UPDATE workspace_run_leases SET state = :state WHERE id = :id"),
                    {"state": lease_state, "id": UUID(draft["lease_url"].rsplit("/", 1)[1])},
                )
            response = client.post(url + "/drafts/abandon", headers=auth, json=draft["request"])
            assert response.status_code == 409, response.text
            assert client.get(url, headers=auth).json()["overlayVersion"] == 1
        finally:
            engine.dispose()


def test_abandon_clears_cumulative_overlay_without_accepting_older_stage_reference(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        draft = _draft_fixture(client, tmp_path)
        auth, url = draft["agent"], draft["task_url"]
        assert client.post(draft["stage_url"] + "/seal", headers=auth).status_code == 200
        second_operation = {
            **draft["stage_request"]["operations"][0],
            "clientOperationId": str(uuid4()),
            "relativePath": "second.txt",
        }
        second = {
            **draft["stage_request"],
            "expectedOverlayVersion": 1,
            "interruptId": "approval-2",
            "operations": [second_operation],
        }
        response = client.post(url + "/overlay-stages", headers=auth, json=second)
        assert response.status_code == 201, response.text
        stage_url = url + "/overlay-stages/" + response.json()["stageId"]
        operation = response.json()["operations"][0]["operationId"]
        assert (
            client.put(
                stage_url + "/contents/" + operation, headers=auth, content=b"draft"
            ).status_code
            == 200
        )
        assert client.post(stage_url + "/seal", headers=auth).status_code == 200
        assert client.post(draft["lease_url"] + "/interrupt", headers=auth).status_code == 200
        exact = {**draft["request"], "interruptId": "approval-2", "expectedOverlayVersion": 2}
        abandoned = client.post(url + "/drafts/abandon", headers=auth, json=exact)
        assert abandoned.status_code == 200, abandoned.text
        assert abandoned.json()["cleanupComplete"] is True
        assert client.post(
            url + "/drafts/abandon", headers=auth, json=draft["request"]
        ).status_code in {404, 409}
        assert {
            item["relativePath"]
            for item in client.get(url + "/files", headers=auth).json()["items"]
        } == {"applied.txt"}
        assert not list(
            (tmp_path / "workspace-sync" / "task-overlays" / draft["task_id"]).glob("*.blob")
        )


def test_abandon_after_two_interrupts_uses_each_stages_physical_lease(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        draft = _draft_fixture(client, tmp_path)
        auth, url = draft["agent"], draft["task_url"]
        assert client.post(draft["stage_url"] + "/seal", headers=auth).status_code == 200
        assert client.post(draft["lease_url"] + "/interrupt", headers=auth).status_code == 200
        thread_id = client.get(url, headers=auth).json()["threadId"]
        lease = client.post(
            f"/api/internal/v1/workspaces/{draft['workspace_id']}/workspace-run-leases",
            headers=auth,
            json={"threadId": thread_id, "runId": str(uuid4()), "workspaceBindingVersion": 1},
        ).json()
        lease_url = "/api/internal/v1/workspace-run-leases/" + lease["leaseId"]
        assert (
            client.post(
                url + "/refresh", headers=auth, json={"leaseId": lease["leaseId"]}
            ).status_code
            == 200
        )
        payload = {
            **draft["stage_request"],
            "leaseId": lease["leaseId"],
            "expectedOverlayVersion": 1,
            "interruptId": "approval-2",
            "operations": [
                {
                    **draft["stage_request"]["operations"][0],
                    "clientOperationId": str(uuid4()),
                    "relativePath": "second.txt",
                }
            ],
        }
        staged = client.post(url + "/overlay-stages", headers=auth, json=payload)
        assert staged.status_code == 201, staged.text
        assert (
            client.post(url + "/overlay-stages", headers=auth, json=payload).json() == staged.json()
        )
        swapped = {**payload, "leaseId": draft["stage_request"]["leaseId"]}
        assert client.post(url + "/overlay-stages", headers=auth, json=swapped).status_code == 409
        stage_url = url + "/overlay-stages/" + staged.json()["stageId"]
        assert (
            client.put(
                stage_url + "/contents/" + staged.json()["operations"][0]["operationId"],
                headers=auth,
                content=b"draft",
            ).status_code
            == 200
        )
        assert client.post(stage_url + "/seal", headers=auth).status_code == 200
        assert client.post(lease_url + "/interrupt", headers=auth).status_code == 200
        exact = {**draft["request"], "interruptId": "approval-2", "expectedOverlayVersion": 2}
        response = client.post(url + "/drafts/abandon", headers=auth, json=exact)
        assert response.status_code == 200, response.text
        assert client.get(lease_url, headers=auth).json()["state"] == "aborted"
        assert client.get(draft["lease_url"], headers=auth).json()["state"] == "interrupted"
        assert (
            client.post(url + "/drafts/abandon", headers=auth, json=exact).json() == response.json()
        )


@pytest.mark.parametrize("case", ["workspace", "thread", "binding", "version", "state", "missing"])
def test_stage_requires_exact_active_lease_owner(
    postgres_url: str, tmp_path: Path, case: str
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        draft = _draft_fixture(client, tmp_path)
        auth, url = draft["agent"], draft["task_url"]
        other = _draft_fixture(client, tmp_path)
        payload = {**draft["stage_request"], "interruptId": "another-interrupt"}
        engine = create_engine(postgres_url)
        try:
            with engine.begin() as connection:
                lease_id = UUID(draft["stage_request"]["leaseId"])
                other_lease = connection.execute(
                    text(
                        "SELECT workspace_id, workspace_binding_id FROM workspace_run_leases WHERE id = :id"
                    ),
                    {"id": UUID(other["stage_request"]["leaseId"])},
                ).one()
                fields = {
                    "workspace": ("workspace_id", other_lease.workspace_id),
                    "thread": ("thread_id", str(uuid4())),
                    "binding": ("workspace_binding_id", other_lease.workspace_binding_id),
                    "version": ("workspace_binding_version", 2),
                    "state": ("state", "interrupted"),
                }
                if case == "missing":
                    payload["leaseId"] = str(uuid4())
                else:
                    field, value = fields[case]
                    connection.execute(
                        text(f"UPDATE workspace_run_leases SET {field} = :value WHERE id = :id"),
                        {"value": value, "id": lease_id},
                    )
            response = client.post(url + "/overlay-stages", headers=auth, json=payload)
            assert response.status_code == 409, response.text
        finally:
            engine.dispose()


@pytest.mark.parametrize("missing_anchor", ["exact", "earlier"])
def test_abandon_refuses_stage_without_persisted_lease_anchor(
    postgres_url: str, tmp_path: Path, missing_anchor: str
) -> None:
    migration_target = "0011_task_overlay_stage_lease" if missing_anchor == "exact" else "head"
    command.upgrade(_migration_config(postgres_url), migration_target)
    with TestClient(_migration_app(postgres_url, tmp_path, migration_target)) as client:
        draft = _draft_fixture(client, tmp_path)
        auth = draft["agent"]
        assert client.post(draft["stage_url"] + "/seal", headers=auth).status_code == 200
        reference = draft["request"]
        if missing_anchor == "earlier":
            payload = {
                **draft["stage_request"],
                "expectedOverlayVersion": 1,
                "interruptId": "approval-2",
                "operations": [
                    {
                        **draft["stage_request"]["operations"][0],
                        "clientOperationId": str(uuid4()),
                        "relativePath": "second.txt",
                    }
                ],
            }
            staged = client.post(draft["task_url"] + "/overlay-stages", headers=auth, json=payload)
            assert staged.status_code == 201, staged.text
            stage_url = draft["task_url"] + "/overlay-stages/" + staged.json()["stageId"]
            assert (
                client.put(
                    stage_url + "/contents/" + staged.json()["operations"][0]["operationId"],
                    headers=auth,
                    content=b"draft",
                ).status_code
                == 200
            )
            assert client.post(stage_url + "/seal", headers=auth).status_code == 200
            reference = {**reference, "interruptId": "approval-2", "expectedOverlayVersion": 2}
        assert client.post(draft["lease_url"] + "/interrupt", headers=auth).status_code == 200
        engine = create_engine(postgres_url)
        try:
            if missing_anchor == "exact":
                # Recreate a pre-0011 row, then verify forward migration never guesses its lease.
                command.downgrade(_migration_config(postgres_url), "0010_knowledge_revision_model")
                command.upgrade(_migration_config(postgres_url), migration_target)
                with engine.connect() as connection:
                    assert (
                        connection.execute(
                            text(
                                "SELECT lease_id FROM workspace_task_overlay_stages WHERE id = :id"
                            ),
                            {"id": UUID(draft["stage_url"].rsplit("/", 1)[1])},
                        ).scalar_one()
                        is None
                    )
            else:
                with engine.begin() as connection:
                    connection.execute(
                        text(
                            "UPDATE workspace_task_overlay_stages SET lease_id = NULL WHERE id = :id"
                        ),
                        {"id": UUID(draft["stage_url"].rsplit("/", 1)[1])},
                    )
            response = client.post(
                draft["task_url"] + "/drafts/abandon", headers=auth, json=reference
            )
            assert response.status_code == 409, response.text
            assert (
                client.get(draft["task_url"], headers=auth).json()["overlayVersion"]
                == reference["expectedOverlayVersion"]
            )
            assert client.get(draft["lease_url"], headers=auth).json()["state"] == "interrupted"
        finally:
            engine.dispose()


@pytest.mark.parametrize("blocker", ["other-active", "other-changeset", "exact-changeset"])
def test_abandon_preserves_other_active_lease_and_changeset_guards(
    postgres_url: str, tmp_path: Path, blocker: str
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        draft = _draft_fixture(client, tmp_path)
        auth, url = draft["agent"], draft["task_url"]
        assert client.post(draft["stage_url"] + "/seal", headers=auth).status_code == 200
        assert client.post(draft["lease_url"] + "/interrupt", headers=auth).status_code == 200
        thread_id = client.get(url, headers=auth).json()["threadId"]
        other = client.post(
            f"/api/internal/v1/workspaces/{draft['workspace_id']}/workspace-run-leases",
            headers=auth,
            json={"threadId": thread_id, "runId": str(uuid4()), "workspaceBindingVersion": 1},
        ).json()
        other_url = "/api/internal/v1/workspace-run-leases/" + other["leaseId"]
        assert (
            client.post(
                url + "/refresh", headers=auth, json={"leaseId": other["leaseId"]}
            ).status_code
            == 200
        )
        if blocker != "other-active":
            assert client.post(other_url + "/interrupt", headers=auth).status_code == 200
            engine = create_engine(postgres_url)
            try:
                with engine.begin() as connection:
                    connection.execute(
                        text(
                            "INSERT INTO workspace_changesets (id, workspace_id, workspace_binding_id, "
                            "workspace_binding_version, lease_id, snapshot_id, sandbox_generation, state, expires_at) "
                            "SELECT :id, workspace_id, workspace_binding_id, workspace_binding_version, id, "
                            "snapshot_id, 1, :state, now() + interval '1 day' FROM workspace_run_leases WHERE id = :lease"
                        ),
                        {
                            "id": uuid4(),
                            "state": "applied" if blocker == "exact-changeset" else "conflicted",
                            "lease": UUID(
                                draft["stage_request"]["leaseId"]
                                if blocker == "exact-changeset"
                                else other["leaseId"]
                            ),
                        },
                    )
            finally:
                engine.dispose()
        response = client.post(url + "/drafts/abandon", headers=auth, json=draft["request"])
        assert response.status_code == 409, response.text
        assert client.get(url, headers=auth).json()["overlayVersion"] == 1
        assert client.get(draft["lease_url"], headers=auth).json()["state"] == "interrupted"


def test_abandon_waits_for_the_real_task_row_lock(postgres_url: str, tmp_path: Path) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        draft = _draft_fixture(client, tmp_path)
        auth = draft["agent"]
        assert client.post(draft["stage_url"] + "/seal", headers=auth).status_code == 200
        assert client.post(draft["lease_url"] + "/interrupt", headers=auth).status_code == 200
        engine = create_engine(postgres_url)
        try:
            with engine.connect() as locker, ThreadPoolExecutor(max_workers=1) as pool:
                transaction = locker.begin()
                locker.execute(
                    text("SELECT id FROM workspace_tasks WHERE id = :id FOR UPDATE"),
                    {"id": UUID(draft["task_id"])},
                )
                pending = pool.submit(
                    client.post,
                    draft["task_url"] + "/drafts/abandon",
                    headers=auth,
                    json=draft["request"],
                )
                blocked = False
                try:
                    deadline = time.monotonic() + 5
                    while time.monotonic() < deadline and not pending.done():
                        with engine.connect() as observer:
                            blocked = bool(
                                observer.scalar(
                                    text(
                                        "SELECT EXISTS (SELECT 1 FROM pg_stat_activity "
                                        "WHERE datname = current_database() AND wait_event_type = 'Lock' "
                                        "AND query LIKE '%workspace_tasks%' AND pid <> pg_backend_pid())"
                                    )
                                )
                            )
                        if blocked:
                            break
                        time.sleep(0.01)
                finally:
                    transaction.rollback()
                response = pending.result(timeout=10)
                assert blocked, "abandon did not wait on the locked task row"
                assert response.status_code == 200, response.text
        finally:
            engine.dispose()


def test_abandon_boundary_commit_without_generation_fails_closed_before_apply(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        draft = _draft_fixture(client, tmp_path)
        auth, url = draft["agent"], draft["task_url"]
        assert client.post(draft["stage_url"] + "/seal", headers=auth).status_code == 200
        request = draft["request"]
        response = client.post(
            url + "/commit",
            headers=auth,
            json={
                "leaseId": draft["lease_url"].rsplit("/", 1)[1],
                "expectedOverlayVersion": 1,
                "draftReference": {
                    "schemaVersion": 1,
                    "taskId": draft["task_id"],
                    "logicalRunId": request["logicalRunId"],
                    "interruptId": "approval-1",
                    "overlayVersion": 1,
                },
            },
        )
        assert response.status_code == 409, response.text
        assert not (draft["root"] / "draft.txt").exists()
        assert client.get(url, headers=auth).json()["overlayVersion"] == 1


def test_commit_racing_abandon_preserves_the_applied_result(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        draft = _draft_fixture(client, tmp_path)
        auth, url = draft["agent"], draft["task_url"]
        assert client.post(draft["stage_url"] + "/seal", headers=auth).status_code == 200
        assert (
            client.post(
                draft["lease_url"] + "/heartbeat",
                headers=auth,
                json={"state": "active", "sandboxGeneration": 1},
            ).status_code
            == 200
        )
        request = draft["request"]
        commit = {
            "leaseId": draft["lease_url"].rsplit("/", 1)[1],
            "expectedOverlayVersion": 1,
            "draftReference": {
                "schemaVersion": 1,
                "taskId": draft["task_id"],
                "logicalRunId": request["logicalRunId"],
                "interruptId": "approval-1",
                "overlayVersion": 1,
            },
        }
        with ThreadPoolExecutor(max_workers=2) as pool:
            applied = pool.submit(client.post, url + "/commit", headers=auth, json=commit)
            abandoned = pool.submit(
                client.post, url + "/drafts/abandon", headers=auth, json=request
            )
            commit_response, abandon_response = (
                applied.result(timeout=15),
                abandoned.result(timeout=15),
            )
        assert commit_response.status_code == 200, commit_response.text
        assert commit_response.json()["state"] == "applied"
        assert abandon_response.status_code == 409, abandon_response.text
        assert (draft["root"] / "draft.txt").read_bytes() == b"draft"
        assert (draft["root"] / "applied.txt").read_bytes() == b"already applied"


def test_unlisting_preserves_binding_files_and_runtime_access(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    public = {"authorization": "Bearer public-token-for-integration-tests"}
    agent = {"authorization": "Bearer agent-token-for-integration-tests"}
    tauri = {"authorization": "Bearer tauri-token-for-integration-tests"}
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/workspaces", headers=public, json={"kind": "managed", "name": "Listing test"}
        ).json()
        workspace_id = created["id"]
        route = f"/api/v1/workspaces/{workspace_id}"
        display_route = f"/api/internal/v1/workspaces/{workspace_id}/workspace-display"
        for denied in (public, agent):
            assert client.get(display_route, headers=denied).status_code == 403
        display = client.get(display_route, headers=tauri)
        assert display.status_code == 200
        root = Path(display.json()["displayPath"])
        marker = root / "retained.txt"
        marker.write_text("keep", encoding="utf-8")
        for _ in range(2):
            removed = client.patch(route, headers=public, json={"isListed": False})
            assert removed.status_code == 200
            assert removed.json()["isListed"] is False
            assert removed.json()["status"] == "active"
            assert removed.json()["primaryWorkspace"] == created["primaryWorkspace"]
        assert workspace_id not in {
            item["id"] for item in client.get("/api/v1/workspaces", headers=public).json()
        }
        assert workspace_id in {
            item["id"]
            for item in client.get("/api/v1/workspaces?includeUnlisted=true", headers=public).json()
        }
        runtime = client.get(
            f"/api/internal/v1/workspaces/{workspace_id}/runtime-binding",
            headers=agent,
            params={"bindingVersion": 1},
        )
        assert runtime.status_code == 200
        assert marker.read_text(encoding="utf-8") == "keep"
        intent = client.post(
            "/api/internal/v1/workspace-folder-intents",
            headers=tauri,
            json={"selectedPath": str(root)},
        )
        assert intent.status_code == 201
        duplicate = client.post(
            "/api/v1/workspaces",
            headers=public,
            json={"kind": "linked", "workspaceIntentId": intent.json()["id"]},
        )
        assert duplicate.status_code == 409
        assert duplicate.json()["error"]["details"]["existingWorkspaceId"] == workspace_id
        restored = client.patch(route, headers=public, json={"isListed": True}).json()
        assert restored["id"] == workspace_id
        assert restored["createdAt"] == created["createdAt"]
        assert restored["isListed"] is True
        rename = client.patch(route, headers=public, json={"name": "  新名称  "}).json()
        assert rename["name"] == "新名称"
        assert rename["primaryWorkspace"] == restored["primaryWorkspace"]
        for invalid in (" ", "名" * 121):
            assert client.patch(route, headers=public, json={"name": invalid}).status_code == 422
        assert client.patch(route, headers=public, json={"name": "名" * 120}).status_code == 200


def _migration_config(database_url: str) -> Config:
    config = Config(str(WORKSPACE_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


def _settings(database_url: str, data_dir: Path) -> Settings:
    return Settings(
        _env_file=None,
        database_url=database_url,
        api_server_public_token="public-token-for-integration-tests",
        api_server_tauri_token="tauri-token-for-integration-tests",
        api_server_agent_token="agent-token-for-integration-tests",
        api_server_data_dir=str(data_dir),
        api_server_allowed_origins="http://localhost:3000",
    )


def _clear_workspaces(database_url: str) -> None:
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM workspace_bindings"))
            connection.execute(text("DELETE FROM workspaces"))
    finally:
        engine.dispose()


def test_public_api_creates_a_managed_workspace_without_exposing_its_root(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    _clear_workspaces(postgres_url)
    app = create_app(_settings(postgres_url, tmp_path))

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/workspaces",
            headers={"authorization": "Bearer public-token-for-integration-tests"},
            json={"kind": "managed", "name": "Bridge Study"},
        )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Bridge Study"
    assert body["primaryWorkspace"]["displayPath"] == "…/workspace"
    assert str(tmp_path) not in response.text
    assert "canonicalRootPrivate" not in response.text


def test_public_api_manages_catalog_detail_patch_and_archive(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    _clear_workspaces(postgres_url)
    app = create_app(_settings(postgres_url, tmp_path))
    headers = {"authorization": "Bearer public-token-for-integration-tests"}

    with TestClient(app) as client:
        first = client.post(
            "/api/v1/workspaces",
            headers=headers,
            json={"kind": "managed", "name": "Bridge Study"},
        )
        second = client.post(
            "/api/v1/workspaces",
            headers=headers,
            json={"kind": "managed", "name": "Plant Room"},
        )
        assert first.status_code == 201
        assert second.status_code == 201
        first_id = first.json()["id"]

        assert client.get("/api/v1/workspaces", headers=headers).status_code == 200
        assert client.get(f"/api/v1/workspaces/{first_id}", headers=headers).status_code == 200
        assert (
            client.patch(
                f"/api/v1/workspaces/{first_id}",
                headers=headers,
                json={"sortOrder": 5},
            ).status_code
            == 200
        )
        rename = client.patch(
            f"/api/v1/workspaces/{first_id}",
            headers=headers,
            json={"name": "Bridge Review"},
        )
        assert rename.status_code == 200
        assert rename.json()["name"] == "Bridge Review"

        catalog = client.get("/api/v1/workspaces", headers=headers)
        assert [workspace["name"] for workspace in catalog.json()] == [
            "Plant Room",
            "Bridge Review",
        ]

        archived = client.patch(
            f"/api/v1/workspaces/{first_id}",
            headers=headers,
            json={"archive": True},
        )
        assert archived.status_code == 200
        assert archived.json()["status"] == "archived"
        assert (
            client.patch(
                f"/api/v1/workspaces/{first_id}",
                headers=headers,
                json={"archive": True},
            ).status_code
            == 200
        )

        active_catalog = client.get("/api/v1/workspaces", headers=headers)
        assert [workspace["name"] for workspace in active_catalog.json()] == ["Plant Room"]
        full_catalog = client.get("/api/v1/workspaces?includeArchived=true", headers=headers)
        assert [workspace["name"] for workspace in full_catalog.json()] == [
            "Plant Room",
            "Bridge Review",
        ]

        archived_rename = client.patch(
            f"/api/v1/workspaces/{first_id}",
            headers=headers,
            json={"name": "Must fail"},
        )
        assert archived_rename.status_code == 409
        assert archived_rename.json()["error"]["category"] == "WORKSPACE_ARCHIVED"

        assert client.get(f"/api/v1/workspaces/{UUID(int=0)}", headers=headers).status_code == 404
        assert (
            client.post(
                "/api/v1/workspaces",
                headers=headers,
                json={"kind": "managed", "name": "Invalid", "unexpected": True},
            ).status_code
            == 422
        )
        assert client.get("/api/v1/workspaces").status_code == 401

    engine = create_engine(postgres_url)
    try:
        with engine.connect() as connection:
            private_root = connection.execute(
                text(
                    "SELECT canonical_root_private FROM workspace_bindings "
                    "WHERE workspace_id = CAST(:workspace_id AS uuid)"
                ),
                {"workspace_id": first_id},
            ).scalar_one()
    finally:
        engine.dispose()

    assert first_id in private_root
    assert "Bridge Study" not in private_root
    assert Path(private_root).is_dir()
