from __future__ import annotations

import asyncio
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select

from src.infrastructure.app_factory import configure_windows_asyncio_policy
from src.infrastructure.config.settings import Settings
from src.infrastructure.database.session import create_session_factory
from src.modules.projects.enums import (
    ProjectKind,
    WorkspaceBindingStatus,
    WorkspaceRunLeaseState,
    WorkspaceSnapshotState,
)
from src.modules.projects.models import (
    Project,
    WorkspaceBinding,
    WorkspaceRunLease,
    WorkspaceSnapshot,
    WorkspaceSnapshotEntry,
)
from src.modules.projects.service import ProjectService
from src.modules.projects.workspace.write_lock import project_file_operation_lock

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _migration_config(database_url: str) -> Config:
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


def _settings(database_url: str, data_dir: Path) -> Settings:
    return Settings(
        _env_file=None,
        database_url=database_url,
        api_server_public_token="public-token-workspace-snapshot-tests",
        api_server_tauri_token="tauri-token-workspace-snapshot-tests",
        api_server_agent_token="agent-token-workspace-snapshot-tests",
        api_server_data_dir=str(data_dir),
        api_server_allowed_origins="http://localhost:3000",
    )


def test_snapshot_service_persists_only_a_stable_preparing_lease(
    postgres_url: str, tmp_path
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "source.txt").write_bytes(b"immutable source")
    data_dir = tmp_path / "api-data"
    data_dir.mkdir()
    project_id = uuid4()
    binding_id = uuid4()
    lease_id = uuid4()

    async def capture_and_read() -> tuple[WorkspaceSnapshot, list[WorkspaceSnapshotEntry]]:
        session_factory = create_session_factory(_settings(postgres_url, data_dir))
        async with session_factory() as session, session.begin():
            project = Project(
                id=project_id,
                name="Snapshot integration project",
                kind=ProjectKind.MANAGED,
                primary_workspace_binding_id=binding_id,
            )
            binding = WorkspaceBinding(
                id=binding_id,
                project_id=project_id,
                kind=ProjectKind.MANAGED,
                canonical_root_private=str(workspace),
                canonical_root_key_private=str(workspace).casefold(),
                display_name="workspace",
                binding_version=1,
                sync_policy_version=1,
                status=WorkspaceBindingStatus.ACTIVE,
            )
            lease = WorkspaceRunLease(
                id=lease_id,
                project_id=project_id,
                workspace_binding_id=binding_id,
                workspace_binding_version=1,
                thread_id=uuid4(),
                run_id=uuid4(),
                state=WorkspaceRunLeaseState.PREPARING,
            )
            session.add_all((project, binding, lease))

        service = ProjectService(session_factory, data_dir)
        captured = await service.capture_workspace_snapshot(project_id, lease_id)
        assert captured.id is not None

        async with session_factory() as session:
            snapshot = await session.scalar(
                select(WorkspaceSnapshot).where(WorkspaceSnapshot.id == captured.id)
            )
            entries = list(
                (
                    await session.scalars(
                        select(WorkspaceSnapshotEntry)
                        .where(WorkspaceSnapshotEntry.snapshot_id == captured.id)
                        .order_by(WorkspaceSnapshotEntry.ordinal)
                    )
                ).all()
            )
            lease = await session.scalar(
                select(WorkspaceRunLease).where(WorkspaceRunLease.id == lease_id)
            )
        assert snapshot is not None
        assert lease is not None
        assert snapshot.state == WorkspaceSnapshotState.COMMITTED
        assert lease.state == WorkspaceRunLeaseState.ACTIVE
        assert lease.snapshot_id == snapshot.id
        return snapshot, entries

    configure_windows_asyncio_policy()
    snapshot, entries = asyncio.run(capture_and_read())

    assert len(entries) == 1
    assert entries[0].relative_path == "source.txt"
    assert entries[0].blob_key is not None
    assert (data_dir / entries[0].blob_key).read_bytes() == b"immutable source"
    assert snapshot.manifest_digest == snapshot.manifest_digest.lower()

    engine = create_engine(postgres_url)
    try:
        with engine.begin() as connection:
            connection.execute(
                WorkspaceSnapshotEntry.__table__.delete().where(
                    WorkspaceSnapshotEntry.snapshot_id == snapshot.id
                )
            )
            connection.execute(
                WorkspaceRunLease.__table__.delete().where(WorkspaceRunLease.id == lease_id)
            )
            connection.execute(
                WorkspaceSnapshot.__table__.delete().where(WorkspaceSnapshot.id == snapshot.id)
            )
            connection.execute(
                WorkspaceBinding.__table__.delete().where(WorkspaceBinding.id == binding_id)
            )
            connection.execute(Project.__table__.delete().where(Project.id == project_id))
    finally:
        engine.dispose()


def test_snapshot_waits_for_a_complete_locked_file_apply(
    postgres_url: str, tmp_path
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    first = workspace / "first.txt"
    second = workspace / "second.txt"
    first.write_bytes(b"first before")
    second.write_bytes(b"second before")
    data_dir = tmp_path / "api-data"
    data_dir.mkdir()
    project_id = uuid4()
    binding_id = uuid4()
    lease_id = uuid4()

    async def capture_after_apply() -> tuple[bytes, bytes]:
        session_factory = create_session_factory(_settings(postgres_url, data_dir))
        async with session_factory() as session, session.begin():
            project = Project(
                id=project_id,
                name="Snapshot apply race project",
                kind=ProjectKind.MANAGED,
                primary_workspace_binding_id=binding_id,
            )
            binding = WorkspaceBinding(
                id=binding_id,
                project_id=project_id,
                kind=ProjectKind.MANAGED,
                canonical_root_private=str(workspace),
                canonical_root_key_private=str(workspace).casefold(),
                display_name="workspace",
                binding_version=1,
                sync_policy_version=1,
                status=WorkspaceBindingStatus.ACTIVE,
            )
            lease = WorkspaceRunLease(
                id=lease_id,
                project_id=project_id,
                workspace_binding_id=binding_id,
                workspace_binding_version=1,
                thread_id=uuid4(),
                run_id=uuid4(),
                state=WorkspaceRunLeaseState.PREPARING,
            )
            session.add_all((project, binding, lease))

        service = ProjectService(session_factory, data_dir)
        first_file_written = asyncio.Event()
        finish_apply = asyncio.Event()

        async def apply_files() -> None:
            async with (
                session_factory() as session,
                session.begin(),
                project_file_operation_lock(session, project_id),
            ):
                first.write_bytes(b"first after")
                first_file_written.set()
                await finish_apply.wait()
                second.write_bytes(b"second after")

        apply_task = asyncio.create_task(apply_files())
        await first_file_written.wait()
        capture_task = asyncio.create_task(
            service.capture_workspace_snapshot(project_id, lease_id)
        )
        await asyncio.sleep(0.05)
        was_blocked_by_apply = not capture_task.done()
        finish_apply.set()
        await apply_task
        snapshot = await capture_task
        async with session_factory() as session:
            entries = list(
                (
                    await session.scalars(
                        select(WorkspaceSnapshotEntry)
                        .where(WorkspaceSnapshotEntry.snapshot_id == snapshot.id)
                        .order_by(WorkspaceSnapshotEntry.ordinal)
                    )
                ).all()
            )
        contents = {
            entry.relative_path: service._snapshot_capturer.blob_store.read_exact(
                entry.blob_key or "", expected_size=entry.size_bytes
            )
            for entry in entries
        }
        assert was_blocked_by_apply
        return contents["first.txt"], contents["second.txt"]

    configure_windows_asyncio_policy()
    captured_files = asyncio.run(capture_after_apply())

    assert captured_files == (b"first after", b"second after")
