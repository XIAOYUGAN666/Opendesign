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
PUBLIC_TOKEN = "public-token-workspace-changeset-api-tests"
TAURI_TOKEN = "tauri-token-workspace-changeset-api-tests"
AGENT_TOKEN = "agent-token-workspace-changeset-api-tests"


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


def test_agent_stages_uploads_and_completes_a_changeset_with_exact_bytes(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    baseline = b"baseline source"
    result = b"changed source"
    with TestClient(app) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Changeset API workspace"},
        )
        assert workspace.status_code == 201
        workspace_id = workspace.json()["id"]
        binding_version = workspace.json()["primaryWorkspace"]["bindingVersion"]
        workspace_root = tmp_path / "workspaces" / workspace_id / "workspace"
        (workspace_root / "source.txt").write_bytes(baseline)
        lease = client.post(
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-run-leases",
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
        assert entries.status_code == 200
        baseline_sha256 = entries.json()["items"][0]["sha256"]
        client_operation_id = str(uuid4())
        staged = client.post(
            f"/api/internal/v1/workspace-run-leases/{lease.json()['leaseId']}/changesets",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
            json={
                "snapshotId": snapshot_id,
                "sandboxGeneration": 1,
                "operations": [
                    {
                        "clientOperationId": client_operation_id,
                        "kind": "modify",
                        "relativePath": "source.txt",
                        "baselineSha256": baseline_sha256,
                        "resultSha256": sha256(result).hexdigest(),
                        "sizeBytes": len(result),
                    }
                ],
            },
        )
        assert staged.status_code == 201
        operation = staged.json()["operations"][0]
        assert operation["clientOperationId"] == client_operation_id
        assert operation["contentRequired"] is True
        uploaded = client.put(
            f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/contents/{operation['operationId']}",
            headers={
                "authorization": f"Bearer {AGENT_TOKEN}",
                "content-length": str(len(result)),
            },
            content=result,
        )
        assert uploaded.status_code == 200
        applied = client.post(
            f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/apply",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )

    assert uploaded.json()["state"] == "ready"
    assert applied.status_code == 200, applied.text
    assert applied.json()["state"] == "applied"
    assert (workspace_root / "source.txt").read_bytes() == result


def test_agent_can_stage_apply_and_materialize_an_empty_file(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    with TestClient(app) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Empty changeset API workspace"},
        )
        assert workspace.status_code == 201
        workspace_id = workspace.json()["id"]
        binding_version = workspace.json()["primaryWorkspace"]["bindingVersion"]
        workspace_root = tmp_path / "workspaces" / workspace_id / "workspace"
        lease = client.post(
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-run-leases",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
            json={
                "threadId": str(uuid4()),
                "runId": str(uuid4()),
                "workspaceBindingVersion": binding_version,
            },
        )
        snapshot = client.post(
            f"/api/internal/v1/workspace-run-leases/{lease.json()['leaseId']}/snapshots",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )
        empty_sha256 = sha256(b"").hexdigest()
        staged = client.post(
            f"/api/internal/v1/workspace-run-leases/{lease.json()['leaseId']}/changesets",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
            json={
                "snapshotId": snapshot.json()["snapshotId"],
                "sandboxGeneration": 1,
                "operations": [
                    {
                        "clientOperationId": str(uuid4()),
                        "kind": "add",
                        "relativePath": "empty.txt",
                        "resultSha256": empty_sha256,
                        "sizeBytes": 0,
                    }
                ],
            },
        )
        assert staged.status_code == 201, staged.text
        operation_id = staged.json()["operations"][0]["operationId"]
        uploaded = client.put(
            f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/contents/{operation_id}",
            headers={
                "authorization": f"Bearer {AGENT_TOKEN}",
                "content-length": "0",
            },
            content=b"",
        )
        applied = client.post(
            f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/apply",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )

    assert uploaded.status_code == 200, uploaded.text
    assert applied.status_code == 200, applied.text
    assert (workspace_root / "empty.txt").read_bytes() == b""
