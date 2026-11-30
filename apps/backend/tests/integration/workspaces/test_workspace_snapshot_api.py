from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from src.interfaces.api.app_factory import create_app
from src.infrastructure.config.settings import Settings

WORKSPACE_ROOT = Path(__file__).resolve().parents[3]
PUBLIC_TOKEN = "public-token-workspace-snapshot-api-tests"
TAURI_TOKEN = "tauri-token-workspace-snapshot-api-tests"
AGENT_TOKEN = "agent-token-workspace-snapshot-api-tests"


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


def test_agent_can_capture_page_and_read_exact_snapshot_bytes(postgres_url: str, tmp_path) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    with TestClient(app) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Snapshot API workspace"},
        )
        assert workspace.status_code == 201
        workspace_id = workspace.json()["id"]
        binding_version = workspace.json()["primaryWorkspace"]["bindingVersion"]
        workspace_root = tmp_path / "workspaces" / workspace_id / "workspace"
        (workspace_root / "source.txt").write_bytes(b"snapshot bytes")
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
        repeated_snapshot = client.post(
            f"/api/internal/v1/workspace-run-leases/{lease.json()['leaseId']}/snapshots",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )
        assert repeated_snapshot.status_code == 201
        assert repeated_snapshot.json() == snapshot.json()
        snapshot_id = snapshot.json()["snapshotId"]
        page = client.get(
            f"/api/internal/v1/workspace-snapshots/{snapshot_id}/files",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )
        entry_id = page.json()["items"][0]["entryId"]
        content = client.get(
            f"/api/internal/v1/workspace-snapshots/{snapshot_id}/files/{entry_id}",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )
        wrong_entry = client.get(
            f"/api/internal/v1/workspace-snapshots/{snapshot_id}/files/{uuid4()}",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )
        public_denied = client.get(
            f"/api/internal/v1/workspace-snapshots/{snapshot_id}/files",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
        )
        tauri_denied = client.get(
            f"/api/internal/v1/workspace-snapshots/{snapshot_id}/files",
            headers={"authorization": f"Bearer {TAURI_TOKEN}"},
        )

    assert page.status_code == 200
    assert page.json()["nextCursor"] is None
    assert page.json()["items"] == [
        {
            "entryId": entry_id,
            "relativePath": "source.txt",
            "sizeBytes": len(b"snapshot bytes"),
            "sha256": content.headers["etag"].strip('"'),
        }
    ]
    assert content.status_code == 200
    assert content.content == b"snapshot bytes"
    assert content.headers["content-type"] == "application/octet-stream"
    assert content.headers["content-length"] == str(len(content.content))
    assert content.headers["x-content-type-options"] == "nosniff"
    assert wrong_entry.status_code == 404
    assert public_denied.status_code == 403
    assert tauri_denied.status_code == 403


def test_snapshot_file_pages_are_ordinally_stable_and_capped_at_64(
    postgres_url: str,
    tmp_path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    with TestClient(app) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Paged snapshot API workspace"},
        )
        assert workspace.status_code == 201
        workspace_id = workspace.json()["id"]
        binding_version = workspace.json()["primaryWorkspace"]["bindingVersion"]
        workspace_root = tmp_path / "workspaces" / workspace_id / "workspace"
        for ordinal in range(65):
            (workspace_root / f"file-{ordinal:03}.txt").write_text(str(ordinal), encoding="utf-8")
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
        first_page = client.get(
            f"/api/internal/v1/workspace-snapshots/{snapshot_id}/files",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )
        second_page = client.get(
            f"/api/internal/v1/workspace-snapshots/{snapshot_id}/files",
            params={"cursor": first_page.json()["nextCursor"]},
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )

    assert first_page.status_code == 200
    assert len(first_page.json()["items"]) == 64
    assert first_page.json()["items"][0]["relativePath"] == "file-000.txt"
    assert first_page.json()["items"][-1]["relativePath"] == "file-063.txt"
    assert first_page.json()["nextCursor"] == 63
    assert second_page.status_code == 200
    assert [item["relativePath"] for item in second_page.json()["items"]] == ["file-064.txt"]
    assert second_page.json()["nextCursor"] is None
