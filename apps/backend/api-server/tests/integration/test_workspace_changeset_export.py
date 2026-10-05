from __future__ import annotations

import io
import json
from hashlib import sha256
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from src.infrastructure.app_factory import create_app
from src.infrastructure.config.settings import Settings

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
PUBLIC_TOKEN = "public-token-workspace-export-tests"
TAURI_TOKEN = "tauri-token-workspace-export-tests"
AGENT_TOKEN = "agent-token-workspace-export-tests"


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


def test_agent_exports_a_ready_changeset_as_a_bounded_safe_zip(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    baseline = b"baseline source"
    changed = b"changed source"
    with TestClient(app) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Export workspace"},
        )
        assert workspace.status_code == 201
        workspace_id = workspace.json()["id"]
        binding_version = workspace.json()["primaryWorkspace"]["bindingVersion"]
        workspace_root = tmp_path / "workspaces" / workspace_id / "workspace"
        (workspace_root / "source.txt").write_bytes(baseline)
        (workspace_root / "delete.txt").write_bytes(b"remove me")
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
        entries = client.get(
            f"/api/internal/v1/workspace-snapshots/{snapshot.json()['snapshotId']}/files",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )
        hashes = {entry["relativePath"]: entry["sha256"] for entry in entries.json()["items"]}
        staged = client.post(
            f"/api/internal/v1/workspace-run-leases/{lease.json()['leaseId']}/changesets",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
            json={
                "snapshotId": snapshot.json()["snapshotId"],
                "sandboxGeneration": 1,
                "operations": [
                    {
                        "clientOperationId": str(uuid4()),
                        "kind": "modify",
                        "relativePath": "source.txt",
                        "baselineSha256": hashes["source.txt"],
                        "resultSha256": sha256(changed).hexdigest(),
                        "sizeBytes": len(changed),
                    },
                    {
                        "clientOperationId": str(uuid4()),
                        "kind": "delete",
                        "relativePath": "delete.txt",
                        "baselineSha256": hashes["delete.txt"],
                    },
                ],
            },
        )
        assert staged.status_code == 201
        change = staged.json()["operations"][0]
        uploaded = client.put(
            f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/contents/{change['operationId']}",
            headers={
                "authorization": f"Bearer {AGENT_TOKEN}",
                "content-length": str(len(changed)),
            },
            content=changed,
        )
        assert uploaded.status_code == 200
        exported = client.get(
            f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/export",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )

    assert exported.status_code == 200, exported.text
    assert exported.headers["content-type"] == "application/zip"
    assert exported.headers["content-disposition"].startswith("attachment; filename=")
    with ZipFile(io.BytesIO(exported.content)) as archive:
        assert archive.namelist() == ["changeset.json", "workspace/source.txt"]
        manifest = json.loads(archive.read("changeset.json"))
        assert manifest["schemaVersion"] == 1
        assert manifest["operations"] == [
            {
                "archivePath": "workspace/source.txt",
                "kind": "modify",
                "relativePath": "source.txt",
                "resultSha256": sha256(changed).hexdigest(),
                "sizeBytes": len(changed),
            },
            {
                "kind": "delete",
                "relativePath": "delete.txt",
            },
        ]
        assert archive.read("workspace/source.txt") == changed


def test_agent_abandons_a_ready_changeset_releases_its_lease_and_is_idempotent(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    result = b"sandbox result"
    with TestClient(app) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Abandon workspace"},
        )
        assert workspace.status_code == 201
        workspace_id = workspace.json()["id"]
        binding_version = workspace.json()["primaryWorkspace"]["bindingVersion"]
        workspace_root = tmp_path / "workspaces" / workspace_id / "workspace"
        (workspace_root / "source.txt").write_bytes(b"baseline")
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
        entries = client.get(
            f"/api/internal/v1/workspace-snapshots/{snapshot.json()['snapshotId']}/files",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )
        staged = client.post(
            f"/api/internal/v1/workspace-run-leases/{lease.json()['leaseId']}/changesets",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
            json={
                "snapshotId": snapshot.json()["snapshotId"],
                "sandboxGeneration": 1,
                "operations": [
                    {
                        "clientOperationId": str(uuid4()),
                        "kind": "modify",
                        "relativePath": "source.txt",
                        "baselineSha256": entries.json()["items"][0]["sha256"],
                        "resultSha256": sha256(result).hexdigest(),
                        "sizeBytes": len(result),
                    }
                ],
            },
        )
        operation_id = staged.json()["operations"][0]["operationId"]
        uploaded = client.put(
            f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/contents/{operation_id}",
            headers={
                "authorization": f"Bearer {AGENT_TOKEN}",
                "content-length": str(len(result)),
            },
            content=result,
        )
        assert uploaded.json()["state"] == "ready"
        abandoned = client.post(
            f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/abandon",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )
        repeated = client.post(
            f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/abandon",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )
        replacement = client.post(
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-run-leases",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
            json={
                "threadId": str(uuid4()),
                "runId": str(uuid4()),
                "workspaceBindingVersion": binding_version,
            },
        )

    assert abandoned.status_code == 200, abandoned.text
    assert abandoned.json()["state"] == "abandoned"
    assert repeated.status_code == 200
    assert replacement.status_code == 201, replacement.text
