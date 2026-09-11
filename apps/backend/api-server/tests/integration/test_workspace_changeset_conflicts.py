from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from src.infrastructure.app_factory import create_app
from src.infrastructure.config.settings import Settings

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PUBLIC_TOKEN = "public-token-workspace-changeset-conflict-tests"
TAURI_TOKEN = "tauri-token-workspace-changeset-conflict-tests"
AGENT_TOKEN = "agent-token-workspace-changeset-conflict-tests"


def _migration_config(database_url: str) -> Config:
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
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


def test_changeset_conflict_keeps_staged_result_and_project_write_lease_blocked(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    baseline = b"baseline"
    staged_result = b"sandbox change"
    with TestClient(app) as client:
        project = client.post(
            "/api/v1/projects",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Changeset conflict project"},
        )
        assert project.status_code == 201
        project_id = project.json()["id"]
        binding_version = project.json()["primaryWorkspace"]["bindingVersion"]
        workspace = tmp_path / "projects" / project_id / "workspace"
        target = workspace / "source.txt"
        target.write_bytes(baseline)
        lease = client.post(
            f"/api/internal/v1/projects/{project_id}/workspace-run-leases",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
            json={
                "threadId": str(uuid4()),
                "runId": str(uuid4()),
                "workspaceBindingVersion": binding_version,
            },
        )
        assert lease.status_code == 201
        snapshot = client.post(
            f"/api/internal/v1/workspace-run-leases/{lease.json()['leaseId']}/snapshots",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )
        assert snapshot.status_code == 201
        snapshot_id = snapshot.json()["snapshotId"]
        entries = client.get(
            f"/api/internal/v1/workspace-snapshots/{snapshot_id}/files",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )
        baseline_sha256 = entries.json()["items"][0]["sha256"]
        staged = client.post(
            f"/api/internal/v1/workspace-run-leases/{lease.json()['leaseId']}/changesets",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
            json={
                "snapshotId": snapshot_id,
                "sandboxGeneration": 1,
                "operations": [
                    {
                        "clientOperationId": str(uuid4()),
                        "kind": "modify",
                        "relativePath": "source.txt",
                        "baselineSha256": baseline_sha256,
                        "resultSha256": sha256(staged_result).hexdigest(),
                        "sizeBytes": len(staged_result),
                    }
                ],
            },
        )
        assert staged.status_code == 201
        target.write_bytes(b"local conflict")
        operation_id = staged.json()["operations"][0]["operationId"]
        conflict = client.put(
            f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/contents/{operation_id}",
            headers={
                "authorization": f"Bearer {AGENT_TOKEN}",
                "content-length": str(len(staged_result)),
            },
            content=staged_result,
        )
        competing_lease = client.post(
            f"/api/internal/v1/projects/{project_id}/workspace-run-leases",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
            json={
                "threadId": str(uuid4()),
                "runId": str(uuid4()),
                "workspaceBindingVersion": binding_version,
            },
        )

    assert conflict.status_code == 409
    assert conflict.json()["error"]["category"] == "WORKSPACE_SYNC_CONFLICT"
    assert competing_lease.status_code == 409
    assert competing_lease.json()["error"]["category"] == "PROJECT_WORKSPACE_BUSY"
