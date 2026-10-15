from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from src.infrastructure.app_factory import create_app
from src.infrastructure.config.settings import Settings
from src.interfaces.api.dependencies import get_workspace_service
from src.modules.workspaces.filesystem.apply_journal import (
    ApplyOperation,
    WorkspaceApplyError,
    WorkspaceApplyExecutor,
)
from src.modules.workspaces.service import WorkspaceService

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
PUBLIC_TOKEN = "public-token-workspace-recovery-tests"
TAURI_TOKEN = "tauri-token-workspace-recovery-tests"
AGENT_TOKEN = "agent-token-workspace-recovery-tests"


class _RaisesAfterFirstMutation(WorkspaceApplyExecutor):
    def apply(self, root: Path, changeset_id: object, operation: ApplyOperation) -> None:
        super().apply(root, changeset_id, operation)  # type: ignore[arg-type]
        raise WorkspaceApplyError("injected interruption")


class _CrashesAfterFirstMutation(WorkspaceApplyExecutor):
    def apply(self, root: Path, changeset_id: object, operation: ApplyOperation) -> None:
        super().apply(root, changeset_id, operation)  # type: ignore[arg-type]
        raise RuntimeError("injected process interruption")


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


@pytest.mark.parametrize("process_interruption", [False, True])
def test_explicit_recovery_restores_the_original_workspace_after_a_crash(
    postgres_url: str,
    tmp_path: Path,
    process_interruption: bool,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    app.dependency_overrides[get_workspace_service] = lambda: WorkspaceService(
        app.state.session_factory,
        tmp_path,
        apply_executor=(
            _CrashesAfterFirstMutation() if process_interruption else _RaisesAfterFirstMutation()
        ),
    )
    baseline = {"first.txt": b"baseline first", "second.txt": b"baseline second"}
    result = {"first.txt": b"changed first", "second.txt": b"changed second"}
    with TestClient(app) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"kind": "managed", "name": "Recovery workspace"},
        )
        assert workspace.status_code == 201
        workspace_id = workspace.json()["id"]
        binding_version = workspace.json()["primaryWorkspace"]["bindingVersion"]
        workspace_root = tmp_path / "workspaces" / workspace_id / "workspace"
        sources = {name: workspace_root / name for name in baseline}
        for name, source in sources.items():
            source.write_bytes(baseline[name])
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
        client_operation_paths = {str(uuid4()): name for name in sorted(result)}
        staged = client.post(
            f"/api/internal/v1/workspace-run-leases/{lease.json()['leaseId']}/changesets",
            headers={"authorization": f"Bearer {AGENT_TOKEN}"},
            json={
                "snapshotId": snapshot.json()["snapshotId"],
                "sandboxGeneration": 1,
                "operations": [
                    {
                        "clientOperationId": client_operation_id,
                        "kind": "modify",
                        "relativePath": name,
                        "baselineSha256": next(
                            item["sha256"]
                            for item in entries.json()["items"]
                            if item["relativePath"] == name
                        ),
                        "resultSha256": sha256(result[name]).hexdigest(),
                        "sizeBytes": len(result[name]),
                    }
                    for client_operation_id, name in client_operation_paths.items()
                ],
            },
        )
        for operation in staged.json()["operations"]:
            content = result[client_operation_paths[operation["clientOperationId"]]]
            uploaded = client.put(
                f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/contents/{operation['operationId']}",
                headers={
                    "authorization": f"Bearer {AGENT_TOKEN}",
                    "content-length": str(len(content)),
                },
                content=content,
            )
        assert uploaded.json()["state"] == "ready"
        if process_interruption:
            with pytest.raises(RuntimeError, match="injected process interruption"):
                client.post(
                    f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/apply",
                    headers={"authorization": f"Bearer {AGENT_TOKEN}"},
                )
        else:
            failed_apply = client.post(
                f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/apply",
                headers={"authorization": f"Bearer {AGENT_TOKEN}"},
            )
        recovered = client.post(
            f"/api/internal/v1/workspace-changesets/{staged.json()['changesetId']}/recover",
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

    if not process_interruption:
        assert failed_apply.status_code == 409
        assert failed_apply.json()["error"]["category"] == "WORKSPACE_APPLY_RECOVERY_REQUIRED"
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["state"] == "abandoned"
    assert {name: source.read_bytes() for name, source in sources.items()} == baseline
    assert not list(workspace_root.glob(".opendesign-apply-*"))
    assert replacement.status_code == 201, replacement.text
