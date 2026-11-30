from __future__ import annotations

from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from src.interfaces.api.app_factory import create_app
from tests.integration.workspaces.test_workspaces_api import _draft_fixture, _migration_config, _settings


def _ready_draft(client: TestClient, tmp_path: Path) -> dict:
    draft = _draft_fixture(client, tmp_path)
    auth, task_url = draft["agent"], draft["task_url"]
    heartbeat = client.post(
        draft["lease_url"] + "/heartbeat",
        headers=auth,
        json={"state": "active", "sandboxGeneration": 1},
    )
    assert heartbeat.status_code == 200, heartbeat.text
    assert client.post(draft["stage_url"] + "/seal", headers=auth).status_code == 200
    assert client.post(draft["lease_url"] + "/interrupt", headers=auth).status_code == 200
    task = client.get(task_url, headers=auth).json()
    lease = client.post(
        f"/api/internal/v1/workspaces/{draft['workspace_id']}/workspace-run-leases",
        headers=auth,
        json={
            "threadId": task["threadId"],
            "runId": str(uuid4()),
            "workspaceBindingVersion": 1,
        },
    )
    assert lease.status_code == 201, lease.text
    lease_id = lease.json()["leaseId"]
    refreshed = client.post(task_url + "/refresh", headers=auth, json={"leaseId": lease_id})
    assert refreshed.status_code == 200, refreshed.text
    new_lease_url = "/api/internal/v1/workspace-run-leases/" + lease_id
    heartbeat = client.post(
        new_lease_url + "/heartbeat",
        headers=auth,
        json={"state": "active", "sandboxGeneration": None},
    )
    assert heartbeat.status_code == 200, heartbeat.text
    reference = {
        "schemaVersion": 1,
        "taskId": draft["task_id"],
        "logicalRunId": draft["request"]["logicalRunId"],
        "interruptId": "approval-1",
        "overlayVersion": 1,
    }
    return {
        **draft,
        "new_lease_url": new_lease_url,
        "commit_body": {
            "leaseId": lease_id,
            "expectedOverlayVersion": 1,
            "draftReference": reference,
        },
    }


def test_sealed_draft_only_commit_uses_verified_source_generation_without_new_sandbox(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        draft = _ready_draft(client, tmp_path)
        auth, url = draft["agent"], draft["task_url"]
        response = client.post(url + "/commit", headers=auth, json=draft["commit_body"])
        assert response.status_code == 200, response.text
        assert response.json()["state"] == "applied"
        assert response.json()["sandboxGeneration"] == 1
        assert client.get(draft["new_lease_url"], headers=auth).json()["sandboxGeneration"] is None
        assert client.get(draft["lease_url"], headers=auth).json()["sandboxGeneration"] == 1
        assert (draft["root"] / "draft.txt").read_bytes() == b"draft"
        assert (
            client.post(url + "/commit", headers=auth, json=draft["commit_body"]).json()
            == response.json()
        )
        wrong = {
            **draft["commit_body"],
            "draftReference": {
                **draft["commit_body"]["draftReference"],
                "interruptId": "another-interrupt",
            },
        }
        assert client.post(url + "/commit", headers=auth, json=wrong).status_code in {404, 409}
        engine = create_engine(postgres_url)
        try:
            with engine.begin() as connection:
                connection.execute(
                    text("UPDATE workspace_run_leases SET sandbox_generation = 2 WHERE id = :id"),
                    {"id": UUID(draft["stage_request"]["leaseId"])},
                )
            assert (
                client.post(url + "/commit", headers=auth, json=draft["commit_body"]).status_code
                == 409
            )
        finally:
            engine.dispose()


@pytest.mark.parametrize(
    "case",
    [
        "ordinary-missing-generation",
        "wrong-run",
        "wrong-interrupt",
        "wrong-task",
        "stale-version",
        "missing-anchor",
        "wrong-anchor",
        "missing-generation",
        "source-aborted",
        "source-unknown",
        "source-snapshot-invalid",
        "old-snapshot",
        "task-snapshot-mismatch",
        "other-active",
        "other-changeset",
    ],
)
def test_sealed_draft_commit_fails_closed_for_unproved_source_or_current_lease(
    postgres_url: str, tmp_path: Path, case: str
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        draft = _ready_draft(client, tmp_path)
        auth, url = draft["agent"], draft["task_url"]
        body = draft["commit_body"]
        reference = body["draftReference"]
        if case == "ordinary-missing-generation":
            body.pop("draftReference")
        elif case == "wrong-run":
            reference["logicalRunId"] = str(uuid4())
        elif case == "wrong-interrupt":
            reference["interruptId"] = "wrong-interrupt"
        elif case == "wrong-task":
            reference["taskId"] = str(uuid4())
        elif case == "stale-version":
            reference["overlayVersion"] = 2
            body["expectedOverlayVersion"] = 2
        engine = create_engine(postgres_url)
        try:
            with engine.begin() as connection:
                source_id = UUID(draft["stage_request"]["leaseId"])
                new_id = UUID(body["leaseId"])
                stage_id = UUID(draft["stage_url"].rsplit("/", 1)[1])
                if case in {"missing-anchor", "wrong-anchor"}:
                    other_id = None
                    if case == "wrong-anchor":
                        other = _draft_fixture(client, tmp_path)
                        other_id = UUID(other["stage_request"]["leaseId"])
                    connection.execute(
                        text(
                            "UPDATE workspace_task_overlay_stages SET lease_id = :lease WHERE id = :id"
                        ),
                        {"lease": other_id, "id": stage_id},
                    )
                elif case == "missing-generation":
                    connection.execute(
                        text(
                            "UPDATE workspace_run_leases SET sandbox_generation = NULL WHERE id = :id"
                        ),
                        {"id": source_id},
                    )
                elif case in {"source-aborted", "source-unknown"}:
                    if case == "source-unknown":
                        connection.execute(
                            text(
                                "UPDATE workspace_run_leases SET state = 'interrupted' WHERE id = :id"
                            ),
                            {"id": new_id},
                        )
                    connection.execute(
                        text("UPDATE workspace_run_leases SET state = :state WHERE id = :id"),
                        {
                            "id": source_id,
                            "state": "aborted" if case == "source-aborted" else "recovery_required",
                        },
                    )
                elif case == "source-snapshot-invalid":
                    connection.execute(
                        text(
                            "UPDATE workspace_snapshots SET state = 'invalidated' WHERE id = (SELECT snapshot_id FROM workspace_run_leases WHERE id = :id)"
                        ),
                        {"id": source_id},
                    )
                elif case == "old-snapshot":
                    connection.execute(
                        text(
                            "UPDATE workspace_run_leases SET snapshot_id = (SELECT snapshot_id FROM workspace_run_leases WHERE id = :source) WHERE id = :id"
                        ),
                        {"source": source_id, "id": new_id},
                    )
                elif case == "task-snapshot-mismatch":
                    connection.execute(
                        text(
                            "UPDATE workspace_tasks SET base_snapshot_id = (SELECT snapshot_id FROM workspace_run_leases WHERE id = :source) WHERE id = :id"
                        ),
                        {"source": source_id, "id": UUID(draft["task_id"])},
                    )
                elif case == "other-changeset":
                    connection.execute(
                        text(
                            "INSERT INTO workspace_changesets (id, workspace_id, workspace_binding_id, workspace_binding_version, lease_id, snapshot_id, sandbox_generation, state, expires_at) SELECT :id, workspace_id, workspace_binding_id, workspace_binding_version, id, snapshot_id, 1, 'conflicted', now() + interval '1 day' FROM workspace_run_leases WHERE id = :lease"
                        ),
                        {"id": uuid4(), "lease": source_id},
                    )
            if case == "other-active":
                assert (
                    client.post(draft["new_lease_url"] + "/interrupt", headers=auth).status_code
                    == 200
                )
                other = client.post(
                    f"/api/internal/v1/workspaces/{draft['workspace_id']}/workspace-run-leases",
                    headers=auth,
                    json={
                        "threadId": client.get(url, headers=auth).json()["threadId"],
                        "runId": str(uuid4()),
                        "workspaceBindingVersion": 1,
                    },
                )
                assert other.status_code == 201, other.text
            response = client.post(url + "/commit", headers=auth, json=body)
            assert response.status_code in {404, 409}, response.text
            assert not (draft["root"] / "draft.txt").exists()
            assert client.get(url, headers=auth).json()["overlayVersion"] == 1
        finally:
            engine.dispose()


def test_sealed_draft_commit_still_detects_file_hash_conflict(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        draft = _ready_draft(client, tmp_path)
        (draft["root"] / "draft.txt").write_bytes(b"independent local change")
        response = client.post(
            draft["task_url"] + "/commit", headers=draft["agent"], json=draft["commit_body"]
        )
        assert response.status_code == 200, response.text
        assert response.json()["state"] == "conflicted"
        assert (
            client.post(
                draft["task_url"] + "/commit", headers=draft["agent"], json=draft["commit_body"]
            ).json()
            == response.json()
        )
        assert (draft["root"] / "draft.txt").read_bytes() == b"independent local change"
        assert (
            client.get(draft["new_lease_url"], headers=draft["agent"]).json()["sandboxGeneration"]
            is None
        )


def test_sealed_draft_commit_after_two_interrupts_preserves_both_stages(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        draft = _ready_draft(client, tmp_path)
        auth, url = draft["agent"], draft["task_url"]
        assert (
            client.post(
                draft["new_lease_url"] + "/heartbeat",
                headers=auth,
                json={"state": "active", "sandboxGeneration": 2},
            ).status_code
            == 200
        )
        payload = {
            **draft["stage_request"],
            "leaseId": draft["commit_body"]["leaseId"],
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
        assert client.post(draft["new_lease_url"] + "/interrupt", headers=auth).status_code == 200
        task = client.get(url, headers=auth).json()
        lease = client.post(
            f"/api/internal/v1/workspaces/{draft['workspace_id']}/workspace-run-leases",
            headers=auth,
            json={
                "threadId": task["threadId"],
                "runId": str(uuid4()),
                "workspaceBindingVersion": 1,
            },
        ).json()
        assert (
            client.post(
                url + "/refresh", headers=auth, json={"leaseId": lease["leaseId"]}
            ).status_code
            == 200
        )
        body = {
            "leaseId": lease["leaseId"],
            "expectedOverlayVersion": 2,
            "draftReference": {
                **draft["commit_body"]["draftReference"],
                "interruptId": "approval-2",
                "overlayVersion": 2,
            },
        }
        response = client.post(url + "/commit", headers=auth, json=body)
        assert response.status_code == 200, response.text
        assert response.json()["state"] == "applied"
        assert response.json()["sandboxGeneration"] == 2
        assert (draft["root"] / "draft.txt").read_bytes() == b"draft"
        assert (draft["root"] / "second.txt").read_bytes() == b"draft"
        assert (
            client.get(
                "/api/internal/v1/workspace-run-leases/" + lease["leaseId"], headers=auth
            ).json()["sandboxGeneration"]
            is None
        )
        for source_url in (draft["lease_url"], draft["new_lease_url"]):
            assert client.get(source_url, headers=auth).json()["state"] == "interrupted"
