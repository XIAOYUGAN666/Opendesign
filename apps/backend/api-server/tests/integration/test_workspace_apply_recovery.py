from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from src.infrastructure.app_factory import create_app
from src.infrastructure.config.settings import Settings
from src.interfaces.api.dependencies import get_project_service
from src.modules.projects.service import ProjectService
from src.modules.projects.workspace.apply_journal import (
    ApplyOperation,
    WorkspaceApplyError,
    WorkspaceApplyExecutor,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PUBLIC_TOKEN = "public-token-workspace-recovery-tests"
TAURI_TOKEN = "tauri-token-workspace-recovery-tests"
AGENT_TOKEN = "agent-token-workspace-recovery-tests"


class _RaisesAfterFirstMutation(WorkspaceApplyExecutor):
    def apply(self, root: Path, changeset_id: object, operation: ApplyOperation) -> None:
        super().apply(root, changeset_id, operation)  # type: ignore[arg-type]
        raise WorkspaceApplyError("injected interruption")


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


def test_explicit_recovery_restores_the_original_workspace_after_a_crash(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    app.dependency_overrides[get_project_service] = lambda: ProjectService(
        app.state.session_factory,
        tmp_path,
        apply_executor=_RaisesAfterFirstMutation(),
    )
    baseline = b"baseline"
    result = b"changed by sandbox"
    with TestClient(app) as client:
        project = client.post(
            "/api/v1/projects",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Recovery project"},
        )
        assert project.status_code == 201
        project_id = project.json()["id"]
        binding_version = project.json()["primaryWorkspace"]["bindingVersion"]
        workspace = tmp_path / "projects" / project_id / "workspace"
        source = workspace / "source.txt"
        source.write_bytes(baseline)
        lease = client.post(
            f"/api/internal/v1/projects/{project_id}/workspace-run-leases",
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
        failed_apply = client.post(
            f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/apply",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )
        recovered = client.post(
            f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/recover",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
        )
        replacement = client.post(
            f"/api/internal/v1/projects/{project_id}/workspace-run-leases",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
            json={
                "threadId": str(uuid4()),
                "runId": str(uuid4()),
                "workspaceBindingVersion": binding_version,
            },
        )

    assert failed_apply.status_code == 409
    assert failed_apply.json()["error"]["category"] == "WORKSPACE_APPLY_RECOVERY_REQUIRED"
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["state"] == "abandoned"
    assert source.read_bytes() == baseline
    assert not list(workspace.glob(".opendesign-apply-*"))
    assert replacement.status_code == 201, replacement.text
