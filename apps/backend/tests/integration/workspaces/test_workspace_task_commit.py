from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from src.interfaces.api.app_factory import create_app
from src.infrastructure.config.settings import Settings

WORKSPACE_ROOT = Path(__file__).resolve().parents[3]
PUBLIC_TOKEN = "public-token-workspace-task-commit-tests"
TAURI_TOKEN = "tauri-token-workspace-task-commit-tests"
AGENT_TOKEN = "agent-token-workspace-task-commit-tests"


def _migration_config(database_url: str) -> Config:
    config = Config(str(WORKSPACE_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


def _settings(database_url: str, data_dir: Path) -> Settings:
    return Settings(
        _env_file=None,
        database_url=database_url,
        api_server_public_token=PUBLIC_TOKEN,
        api_server_tauri_token=TAURI_TOKEN,
        api_server_agent_token=AGENT_TOKEN,
        api_server_data_dir=str(data_dir),
        api_server_allowed_origins="http://localhost:3000",
    )


def test_same_path_task_commit_stays_exportable_after_another_thread_changes_it(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    original = b"original"
    task_result = b"conversation draft"
    local_result = b"newer local file"
    with TestClient(app) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Task commit conflict"},
        )
        assert workspace.status_code == 201, workspace.text
        workspace_id = workspace.json()["id"]
        binding_version = workspace.json()["primaryWorkspace"]["bindingVersion"]
        workspace_root = tmp_path / "workspaces" / workspace_id / "workspace"
        source = workspace_root / "source.txt"
        source.write_bytes(original)
        thread_id = str(uuid4())
        run_one = str(uuid4())
        auth = {"authorization": f"Bearer {AGENT_TOKEN}"}
        task = client.post(
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-tasks",
            headers=auth,
            json={"threadId": thread_id, "workspaceBindingVersion": binding_version},
        )
        lease_one = client.post(
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-run-leases",
            headers=auth,
            json={
                "threadId": thread_id,
                "runId": run_one,
                "workspaceBindingVersion": binding_version,
            },
        )
        refreshed = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/refresh",
            headers=auth,
            json={"leaseId": lease_one.json()["leaseId"]},
        )
        assert refreshed.status_code == 200, refreshed.text
        manifest = client.get(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/files",
            headers=auth,
        )
        baseline_sha = manifest.json()["items"][0]["sha256"]
        stage = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/overlay-stages",
            headers=auth,
            json={
                "leaseId": lease_one.json()["leaseId"],
                "expectedOverlayVersion": 0,
                "logicalRunId": run_one,
                "interruptId": None,
                "operations": [
                    {
                        "clientOperationId": str(uuid4()),
                        "kind": "modify",
                        "relativePath": "source.txt",
                        "baselineSha256": baseline_sha,
                        "resultSha256": sha256(task_result).hexdigest(),
                        "sizeBytes": len(task_result),
                    }
                ],
            },
        )
        operation_id = stage.json()["operations"][0]["operationId"]
        uploaded = client.put(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/overlay-stages/{stage.json()['stageId']}/contents/{operation_id}",
            headers={**auth, "content-length": str(len(task_result))},
            content=task_result,
        )
        assert uploaded.status_code == 200, uploaded.text
        sealed = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/overlay-stages/{stage.json()['stageId']}/seal",
            headers=auth,
        )
        assert sealed.json()["overlayVersion"] == 1
        interrupted = client.post(
            f"/api/internal/v1/workspace-run-leases/{lease_one.json()['leaseId']}/interrupt",
            headers=auth,
        )
        assert interrupted.status_code == 200, interrupted.text

        source.write_bytes(local_result)
        run_two = str(uuid4())
        lease_two = client.post(
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-run-leases",
            headers=auth,
            json={
                "threadId": thread_id,
                "runId": run_two,
                "workspaceBindingVersion": binding_version,
            },
        )
        refreshed = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/refresh",
            headers=auth,
            json={"leaseId": lease_two.json()["leaseId"]},
        )
        assert refreshed.status_code == 409, refreshed.text
        assert refreshed.json()["error"]["category"] == "WORKSPACE_SYNC_CONFLICT"
        heartbeat = client.post(
            f"/api/internal/v1/workspace-run-leases/{lease_two.json()['leaseId']}/heartbeat",
            headers=auth,
            json={"state": "active", "sandboxGeneration": 2},
        )
        assert heartbeat.status_code == 200, heartbeat.text
        committed = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/commit",
            headers=auth,
            json={"leaseId": lease_two.json()["leaseId"], "expectedOverlayVersion": 1},
        )
        exported = client.get(
            f"/api/internal/v1/workspace-changesets/{committed.json()['changesetId']}/export",
            headers=auth,
        )
        retained = client.get(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/files",
            headers=auth,
        )

    assert committed.status_code == 200, committed.text
    assert committed.json()["state"] == "conflicted"
    assert exported.status_code == 200
    assert exported.headers["content-type"] == "application/zip"
    assert source.read_bytes() == local_result
    assert retained.json()["overlayVersion"] == 1
    assert retained.json()["items"][0]["sha256"] == sha256(task_result).hexdigest()


def test_refresh_rebases_overlay_after_an_untouched_file_changes(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    original = b"original source"
    draft = b"task draft"
    initial_notes = b"initial notes"
    updated_notes = b"newer notes from another conversation"
    with TestClient(app) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Task overlay rebase"},
        )
        assert workspace.status_code == 201, workspace.text
        workspace_id = workspace.json()["id"]
        binding_version = workspace.json()["primaryWorkspace"]["bindingVersion"]
        workspace_root = tmp_path / "workspaces" / workspace_id / "workspace"
        source = workspace_root / "source.txt"
        notes = workspace_root / "notes.txt"
        source.write_bytes(original)
        notes.write_bytes(initial_notes)
        thread_id = str(uuid4())
        auth = {"authorization": f"Bearer {AGENT_TOKEN}"}
        task = client.post(
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-tasks",
            headers=auth,
            json={"threadId": thread_id, "workspaceBindingVersion": binding_version},
        )
        run_one = str(uuid4())
        lease_one = client.post(
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-run-leases",
            headers=auth,
            json={
                "threadId": thread_id,
                "runId": run_one,
                "workspaceBindingVersion": binding_version,
            },
        )
        refreshed = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/refresh",
            headers=auth,
            json={"leaseId": lease_one.json()["leaseId"]},
        )
        assert refreshed.status_code == 200, refreshed.text
        manifest = client.get(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/files",
            headers=auth,
        )
        source_hash = next(
            item["sha256"]
            for item in manifest.json()["items"]
            if item["relativePath"] == "source.txt"
        )
        stage = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/overlay-stages",
            headers=auth,
            json={
                "leaseId": lease_one.json()["leaseId"],
                "expectedOverlayVersion": 0,
                "logicalRunId": run_one,
                "interruptId": None,
                "operations": [
                    {
                        "clientOperationId": str(uuid4()),
                        "kind": "modify",
                        "relativePath": "source.txt",
                        "baselineSha256": source_hash,
                        "resultSha256": sha256(draft).hexdigest(),
                        "sizeBytes": len(draft),
                    }
                ],
            },
        )
        operation_id = stage.json()["operations"][0]["operationId"]
        uploaded = client.put(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/overlay-stages/{stage.json()['stageId']}/contents/{operation_id}",
            headers={**auth, "content-length": str(len(draft))},
            content=draft,
        )
        assert uploaded.status_code == 200, uploaded.text
        sealed = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/overlay-stages/{stage.json()['stageId']}/seal",
            headers=auth,
        )
        assert sealed.status_code == 200, sealed.text
        interrupted = client.post(
            f"/api/internal/v1/workspace-run-leases/{lease_one.json()['leaseId']}/interrupt",
            headers=auth,
        )
        assert interrupted.status_code == 200, interrupted.text

        notes.write_bytes(updated_notes)
        run_two = str(uuid4())
        lease_two = client.post(
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-run-leases",
            headers=auth,
            json={
                "threadId": thread_id,
                "runId": run_two,
                "workspaceBindingVersion": binding_version,
            },
        )
        refreshed = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/refresh",
            headers=auth,
            json={"leaseId": lease_two.json()["leaseId"]},
        )
        effective = client.get(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/files",
            headers=auth,
        )
        heartbeat = client.post(
            f"/api/internal/v1/workspace-run-leases/{lease_two.json()['leaseId']}/heartbeat",
            headers=auth,
            json={"state": "active", "sandboxGeneration": 2},
        )
        committed = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/commit",
            headers=auth,
            json={"leaseId": lease_two.json()["leaseId"], "expectedOverlayVersion": 1},
        )

    assert refreshed.status_code == 200, refreshed.text
    assert {item["relativePath"] for item in effective.json()["items"]} == {
        "notes.txt",
        "source.txt",
    }
    assert heartbeat.status_code == 200, heartbeat.text
    assert committed.status_code == 200, committed.text
    assert committed.json()["state"] == "applied"
    assert notes.read_bytes() == updated_notes
    assert source.read_bytes() == draft
