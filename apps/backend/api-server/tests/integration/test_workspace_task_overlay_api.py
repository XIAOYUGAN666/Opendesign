from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from src.infrastructure.app_factory import create_app
from src.infrastructure.config.settings import Settings

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
PUBLIC_TOKEN = "public-token-workspace-task-overlay-tests"
TAURI_TOKEN = "tauri-token-workspace-task-overlay-tests"
AGENT_TOKEN = "agent-token-workspace-task-overlay-tests"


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


def test_task_overlay_stages_compose_and_survive_service_recreation(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    original = b"original draft"
    first_result = b"first draft result"
    final_result = b"final draft result"
    with TestClient(app) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Task overlay workspace"},
        )
        assert workspace.status_code == 201, workspace.text
        workspace_id = workspace.json()["id"]
        binding_version = workspace.json()["primaryWorkspace"]["bindingVersion"]
        workspace_root = tmp_path / "workspaces" / workspace_id / "workspace"
        (workspace_root / "draft.txt").write_bytes(original)
        (workspace_root / "keep.txt").write_bytes(b"unchanged")
        thread_id = str(uuid4())
        run_id = str(uuid4())
        auth = {"authorization": f"Bearer {AGENT_TOKEN}"}
        task = client.post(
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-tasks",
            headers=auth,
            json={"threadId": thread_id, "workspaceBindingVersion": binding_version},
        )
        lease = client.post(
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-run-leases",
            headers=auth,
            json={
                "threadId": thread_id,
                "runId": run_id,
                "workspaceBindingVersion": binding_version,
            },
        )
        assert task.status_code == lease.status_code == 201
        refreshed = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/refresh",
            headers=auth,
            json={"leaseId": lease.json()["leaseId"]},
        )
        assert refreshed.status_code == 200, refreshed.text
        manifest = client.get(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/files",
            headers=auth,
        )
        assert manifest.status_code == 200, manifest.text
        hashes = {item["relativePath"]: item["sha256"] for item in manifest.json()["items"]}

        first_stage_request = {
            "leaseId": lease.json()["leaseId"],
            "expectedOverlayVersion": 0,
            "logicalRunId": run_id,
            "interruptId": None,
            "operations": [
                {
                    "clientOperationId": str(uuid4()),
                    "kind": "modify",
                    "relativePath": "draft.txt",
                    "baselineSha256": hashes["draft.txt"],
                    "resultSha256": sha256(first_result).hexdigest(),
                    "sizeBytes": len(first_result),
                },
                {
                    "clientOperationId": str(uuid4()),
                    "kind": "add",
                    "relativePath": "scratch.txt",
                    "resultSha256": sha256(b"temporary").hexdigest(),
                    "sizeBytes": len(b"temporary"),
                },
            ],
        }
        first_stage = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/overlay-stages",
            headers=auth,
            json=first_stage_request,
        )
        duplicate_stage = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/overlay-stages",
            headers=auth,
            json=first_stage_request,
        )
        assert first_stage.status_code == 201, first_stage.text
        assert duplicate_stage.json()["stageId"] == first_stage.json()["stageId"]
        for operation in first_stage.json()["operations"]:
            content = (
                first_result
                if operation["clientOperationId"]
                == first_stage_request["operations"][0]["clientOperationId"]
                else b"temporary"
            )
            uploaded = client.put(
                f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/overlay-stages/{first_stage.json()['stageId']}/contents/{operation['operationId']}",
                headers={**auth, "content-length": str(len(content))},
                content=content,
            )
            assert uploaded.status_code == 200, uploaded.text
        sealed = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/overlay-stages/{first_stage.json()['stageId']}/seal",
            headers=auth,
        )
        assert sealed.status_code == 200, sealed.text
        assert sealed.json()["overlayVersion"] == 1

        second_stage_request = {
            "leaseId": lease.json()["leaseId"],
            "expectedOverlayVersion": 1,
            "logicalRunId": run_id,
            "interruptId": None,
            "operations": [
                {
                    "clientOperationId": str(uuid4()),
                    "kind": "modify",
                    "relativePath": "draft.txt",
                    "baselineSha256": sha256(first_result).hexdigest(),
                    "resultSha256": sha256(final_result).hexdigest(),
                    "sizeBytes": len(final_result),
                },
                {
                    "clientOperationId": str(uuid4()),
                    "kind": "delete",
                    "relativePath": "scratch.txt",
                    "baselineSha256": sha256(b"temporary").hexdigest(),
                },
            ],
        }
        second_stage = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/overlay-stages",
            headers=auth,
            json=second_stage_request,
        )
        assert second_stage.status_code == 201, second_stage.text
        conflicting_stage_request = {
            **second_stage_request,
            "operations": [
                {
                    **second_stage_request["operations"][0],
                    "resultSha256": sha256(b"different result").hexdigest(),
                },
                second_stage_request["operations"][1],
            ],
        }
        conflicting_stage = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/overlay-stages",
            headers=auth,
            json=conflicting_stage_request,
        )
        assert conflicting_stage.status_code == 409
        operation = second_stage.json()["operations"][0]
        wrong_bytes = b"x" * len(final_result)
        rejected_upload = client.put(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/overlay-stages/{second_stage.json()['stageId']}/contents/{operation['operationId']}",
            headers={**auth, "content-length": str(len(wrong_bytes))},
            content=wrong_bytes,
        )
        assert rejected_upload.status_code == 422
        still_sealed = client.get(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/files",
            headers=auth,
        )
        still_sealed_draft = next(
            item for item in still_sealed.json()["items"] if item["relativePath"] == "draft.txt"
        )
        assert still_sealed_draft["sha256"] == sha256(first_result).hexdigest()
        uploaded = client.put(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/overlay-stages/{second_stage.json()['stageId']}/contents/{operation['operationId']}",
            headers={**auth, "content-length": str(len(final_result))},
            content=final_result,
        )
        assert uploaded.status_code == 200, uploaded.text
        second_sealed = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/overlay-stages/{second_stage.json()['stageId']}/seal",
            headers=auth,
        )
        assert second_sealed.status_code == 200, second_sealed.text
        effective_manifest = client.get(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/files",
            headers=auth,
        )
        effective = {item["relativePath"]: item for item in effective_manifest.json()["items"]}
        assert set(effective) == {"draft.txt", "keep.txt"}
        read_result = client.get(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/files/{effective['draft.txt']['entryId']}",
            headers=auth,
        )
        heartbeat = client.post(
            f"/api/internal/v1/workspace-run-leases/{lease.json()['leaseId']}/heartbeat",
            headers=auth,
            json={"state": "active", "sandboxGeneration": 1},
        )
        assert heartbeat.status_code == 200, heartbeat.text
        committed = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/commit",
            headers=auth,
            json={"leaseId": lease.json()["leaseId"], "expectedOverlayVersion": 2},
        )
        retried_commit = client.post(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}/commit",
            headers=auth,
            json={"leaseId": lease.json()["leaseId"], "expectedOverlayVersion": 2},
        )
        cleared_task = client.get(
            f"/api/internal/v1/workspace-tasks/{task.json()['taskId']}",
            headers=auth,
        )

    assert read_result.content == final_result
    assert committed.status_code == 200, committed.text
    assert committed.json()["state"] == "applied"
    assert retried_commit.json()["changesetId"] == committed.json()["changesetId"]
    assert cleared_task.json()["overlayVersion"] == 3
    assert cleared_task.json()["baseSnapshotId"] is None
    assert (workspace_root / "draft.txt").read_bytes() == final_result
    assert not (workspace_root / "scratch.txt").exists()
