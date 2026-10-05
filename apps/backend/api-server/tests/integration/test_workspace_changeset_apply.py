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
PUBLIC_TOKEN = "public-token-workspace-apply-tests"
TAURI_TOKEN = "tauri-token-workspace-apply-tests"
AGENT_TOKEN = "agent-token-workspace-apply-tests"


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


def test_late_local_conflict_returns_an_error_and_never_overwrites_local_bytes(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    baseline = b"baseline"
    sandbox_result = b"sandbox result"
    local_result = b"local edit after staging"
    with TestClient(app) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Late conflict workspace"},
        )
        assert workspace.status_code == 201
        workspace_id = workspace.json()["id"]
        binding_version = workspace.json()["primaryWorkspace"]["bindingVersion"]
        workspace_root = tmp_path / "workspaces" / workspace_id / "workspace"
        source = workspace_root / "source.txt"
        source.write_bytes(baseline)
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
                        "resultSha256": sha256(sandbox_result).hexdigest(),
                        "sizeBytes": len(sandbox_result),
                    }
                ],
            },
        )
        operation_id = staged.json()["operations"][0]["operationId"]
        uploaded = client.put(
            f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/contents/{operation_id}",
            headers={
                "authorization": f"Bearer {AGENT_TOKEN}",
                "content-length": str(len(sandbox_result)),
            },
            content=sandbox_result,
        )
        assert uploaded.json()["state"] == "ready"
        source.write_bytes(local_result)
        applied = client.post(
            f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/apply",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )
        exported = client.get(
            f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/export",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )

    assert applied.status_code == 409, applied.text
    assert applied.json()["error"]["category"] == "WORKSPACE_SYNC_CONFLICT"
    assert source.read_bytes() == local_result
    assert not list(workspace_root.glob(".opendesign-apply-*"))
    assert exported.status_code == 200
    assert exported.headers["content-type"] == "application/zip"


def test_distinct_threads_commit_changes_to_disjoint_files_from_one_revision(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    baseline_a = b"baseline a"
    baseline_b = b"baseline b"
    result_a = b"result a"
    result_b = b"result b"
    with TestClient(app) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Disjoint conversation commits"},
        )
        assert workspace.status_code == 201
        workspace_id = workspace.json()["id"]
        binding_version = workspace.json()["primaryWorkspace"]["bindingVersion"]
        workspace_root = tmp_path / "workspaces" / workspace_id / "workspace"
        source_a = workspace_root / "a.txt"
        source_b = workspace_root / "b.txt"
        source_a.write_bytes(baseline_a)
        source_b.write_bytes(baseline_b)
        auth = {"authorization": f"Bearer {AGENT_TOKEN}"}

        def open_snapshot() -> tuple[str, str, dict[str, str]]:
            lease = client.post(
                f"/api/internal/v1/workspaces/{workspace_id}/workspace-run-leases",
                headers=auth,
                json={
                    "threadId": str(uuid4()),
                    "runId": str(uuid4()),
                    "workspaceBindingVersion": binding_version,
                },
            )
            assert lease.status_code == 201, lease.text
            snapshot = client.post(
                f"/api/internal/v1/workspace-run-leases/{lease.json()['leaseId']}/snapshots",
                headers=auth,
            )
            assert snapshot.status_code == 201, snapshot.text
            entries = client.get(
                f"/api/internal/v1/workspace-snapshots/{snapshot.json()['snapshotId']}/files",
                headers=auth,
            )
            hashes = {item["relativePath"]: item["sha256"] for item in entries.json()["items"]}
            return lease.json()["leaseId"], snapshot.json()["snapshotId"], hashes

        lease_a, snapshot_a, hashes_a = open_snapshot()
        lease_b, snapshot_b, hashes_b = open_snapshot()

        def stage_and_upload(
            lease_id: str,
            snapshot_id: str,
            relative_path: str,
            baseline_hash: str,
            content: bytes,
        ) -> str:
            staged = client.post(
                f"/api/internal/v1/workspace-run-leases/{lease_id}/changesets",
                headers=auth,
                json={
                    "snapshotId": snapshot_id,
                    "sandboxGeneration": 1,
                    "operations": [
                        {
                            "clientOperationId": str(uuid4()),
                            "kind": "modify",
                            "relativePath": relative_path,
                            "baselineSha256": baseline_hash,
                            "resultSha256": sha256(content).hexdigest(),
                            "sizeBytes": len(content),
                        }
                    ],
                },
            )
            assert staged.status_code == 201, staged.text
            operation_id = staged.json()["operations"][0]["operationId"]
            uploaded = client.put(
                f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/contents/{operation_id}",
                headers={**auth, "content-length": str(len(content))},
                content=content,
            )
            assert uploaded.status_code == 200, uploaded.text
            assert uploaded.json()["state"] == "ready"
            return staged.json()["changesetId"]

        changeset_a = stage_and_upload(lease_a, snapshot_a, "a.txt", hashes_a["a.txt"], result_a)
        changeset_b = stage_and_upload(lease_b, snapshot_b, "b.txt", hashes_b["b.txt"], result_b)
        applied_a = client.post(
            f"/api/internal/v1/workspace-changesets/{changeset_a}/apply", headers=auth
        )
        applied_b = client.post(
            f"/api/internal/v1/workspace-changesets/{changeset_b}/apply", headers=auth
        )

    assert applied_a.status_code == 200, applied_a.text
    assert applied_b.status_code == 200, applied_b.text
    assert applied_a.json()["state"] == applied_b.json()["state"] == "applied"
    assert source_a.read_bytes() == result_a
    assert source_b.read_bytes() == result_b


def test_empty_changeset_apply_is_idempotent_and_does_not_increment_workspace_revision(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    with TestClient(app) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Empty changeset workspace"},
        )
        assert workspace.status_code == 201
        workspace_id = workspace.json()["id"]
        binding_version = workspace.json()["primaryWorkspace"]["bindingVersion"]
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
        staged = client.post(
            f"/api/internal/v1/workspace-run-leases/{lease.json()['leaseId']}/changesets",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
            json={
                "snapshotId": snapshot.json()["snapshotId"],
                "sandboxGeneration": 1,
                "operations": [],
            },
        )
        assert staged.json()["state"] == "ready"
        first_apply = client.post(
            f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/apply",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )
        repeated_apply = client.post(
            f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/apply",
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
        replacement_snapshot = client.post(
            f"/api/internal/v1/workspace-run-leases/{replacement.json()['leaseId']}/snapshots",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )

    assert first_apply.status_code == 200, first_apply.text
    assert repeated_apply.status_code == 200, repeated_apply.text
    assert first_apply.json()["state"] == "applied"
    assert repeated_apply.json()["state"] == "applied"
    assert replacement_snapshot.json()["workspaceRevision"] == 1
