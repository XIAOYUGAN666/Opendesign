from __future__ import annotations

from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DatabaseError, IntegrityError

from src.modules.workspaces.models import (
    WorkspaceApplyJournal,
    WorkspaceApplyJournalStep,
    WorkspaceChange,
    WorkspaceChangeSet,
    WorkspaceRunLease,
    WorkspaceSnapshot,
    WorkspaceSnapshotEntry,
)

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]


def _migration_config(database_url: str) -> Config:
    config = Config(str(WORKSPACE_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


def _migrate_to_head(database_url: str) -> None:
    command.upgrade(_migration_config(database_url), "head")


def _seed_workspace_and_binding(connection) -> tuple[UUID, UUID]:
    workspace_id = uuid4()
    binding_id = uuid4()
    private_root = f"private-root-{binding_id}"
    connection.execute(
        text(
            """
            INSERT INTO workspaces (
              id, name, kind, status, sort_order, primary_workspace_binding_id
            ) VALUES (
              :workspace_id, 'sync test', 'managed', 'active', 0, :binding_id
            )
            """
        ),
        {"workspace_id": workspace_id, "binding_id": binding_id},
    )
    connection.execute(
        text(
            """
            INSERT INTO workspace_bindings (
              id, workspace_id, kind, canonical_root_private,
              canonical_root_key_private, display_name, binding_version,
              sync_policy_version, status
            ) VALUES (
              :binding_id, :workspace_id, 'managed', :private_root,
              :private_root, 'sync test', 1, 1, 'active'
            )
            """
        ),
        {
            "workspace_id": workspace_id,
            "binding_id": binding_id,
            "private_root": private_root,
        },
    )
    return workspace_id, binding_id


def _snapshot(
    connection, workspace_id: UUID, binding_id: UUID, *, snapshot_id: UUID | None = None
) -> UUID:
    snapshot_id = snapshot_id or uuid4()
    connection.execute(
        text(
            """
            INSERT INTO workspace_snapshots (
              id, workspace_id, workspace_binding_id, workspace_binding_version,
              workspace_revision, sync_policy_version, state, manifest_digest
            ) VALUES (
              :snapshot_id, :workspace_id, :binding_id, 1, 1, 1, 'committed', :digest
            )
            """
        ),
        {
            "snapshot_id": snapshot_id,
            "workspace_id": workspace_id,
            "binding_id": binding_id,
            "digest": "a" * 64,
        },
    )
    return snapshot_id


def test_workspace_sync_models_have_the_expected_aggregate_tables() -> None:
    assert WorkspaceSnapshot.__tablename__ == "workspace_snapshots"
    assert WorkspaceSnapshotEntry.__tablename__ == "workspace_snapshot_entries"
    assert WorkspaceRunLease.__tablename__ == "workspace_run_leases"
    assert WorkspaceChangeSet.__tablename__ == "workspace_changesets"
    assert WorkspaceChange.__tablename__ == "workspace_changes"
    assert WorkspaceApplyJournal.__tablename__ == "workspace_apply_journals"
    assert WorkspaceApplyJournalStep.__tablename__ == "workspace_apply_journal_steps"


def test_workspace_revision_and_active_lease_constraints(postgres_url: str) -> None:
    _migrate_to_head(postgres_url)
    engine = create_engine(postgres_url)
    try:
        with engine.begin() as connection:
            workspace_id, binding_id = _seed_workspace_and_binding(connection)
            snapshot_id = _snapshot(connection, workspace_id, binding_id)
            revision = connection.execute(
                text("SELECT workspace_revision FROM workspace_bindings WHERE id = :binding_id"),
                {"binding_id": binding_id},
            ).scalar_one()
            assert revision == 1

            with pytest.raises(DatabaseError), connection.begin_nested():
                connection.execute(
                    text(
                        "UPDATE workspace_bindings SET workspace_revision = 0 "
                        "WHERE id = :binding_id"
                    ),
                    {"binding_id": binding_id},
                )

            connection.execute(
                text("UPDATE workspace_bindings SET workspace_revision = 2 WHERE id = :binding_id"),
                {"binding_id": binding_id},
            )
            with pytest.raises(DatabaseError), connection.begin_nested():
                connection.execute(
                    text(
                        "UPDATE workspace_bindings SET workspace_revision = 1 "
                        "WHERE id = :binding_id"
                    ),
                    {"binding_id": binding_id},
                )

            first_lease_id = uuid4()
            values = {
                "lease_id": first_lease_id,
                "workspace_id": workspace_id,
                "binding_id": binding_id,
                "snapshot_id": snapshot_id,
                "thread_id": uuid4(),
                "run_id": uuid4(),
            }
            connection.execute(
                text(
                    """
                    INSERT INTO workspace_run_leases (
                      id, workspace_id, workspace_binding_id, workspace_binding_version,
                      snapshot_id, thread_id, run_id, state
                    ) VALUES (
                      :lease_id, :workspace_id, :binding_id, 1, :snapshot_id,
                      :thread_id, :run_id, 'active'
                    )
                    """
                ),
                values,
            )
            values["lease_id"] = uuid4()
            values["thread_id"] = uuid4()
            values["run_id"] = uuid4()
            # Another Thread owns an independent active lease in this Workspace.
            connection.execute(
                text("""
                    INSERT INTO workspace_run_leases (
                      id, workspace_id, workspace_binding_id, workspace_binding_version,
                      snapshot_id, thread_id, run_id, state
                    ) VALUES (
                      :lease_id, :workspace_id, :binding_id, 1, :snapshot_id,
                      :thread_id, :run_id, 'active'
                    )
                """),
                values,
            )
            values["lease_id"] = uuid4()
            values["run_id"] = uuid4()
            with pytest.raises(IntegrityError), connection.begin_nested():
                connection.execute(
                    text(
                        """
                            INSERT INTO workspace_run_leases (
                              id, workspace_id, workspace_binding_id, workspace_binding_version,
                              snapshot_id, thread_id, run_id, state
                            ) VALUES (
                              :lease_id, :workspace_id, :binding_id, 1, :snapshot_id,
                              :thread_id, :run_id, 'active'
                            )
                            """
                    ),
                    values,
                )
    finally:
        engine.dispose()


def test_snapshot_changeset_and_journal_constraints(postgres_url: str) -> None:
    _migrate_to_head(postgres_url)
    engine = create_engine(postgres_url)
    try:
        with engine.begin() as connection:
            workspace_id, binding_id = _seed_workspace_and_binding(connection)
            snapshot_id = _snapshot(connection, workspace_id, binding_id)
            entry_id = uuid4()
            entry = {
                "entry_id": entry_id,
                "snapshot_id": snapshot_id,
                "relative_path": "src/model.py",
                "casefolded_path_key": "src/model.py",
            }
            connection.execute(
                text(
                    """
                    INSERT INTO workspace_snapshot_entries (
                      id, snapshot_id, ordinal, relative_path, casefolded_path_key,
                      sha256, size_bytes, blob_key
                    ) VALUES (
                      :entry_id, :snapshot_id, 0, :relative_path, :casefolded_path_key,
                      :sha256, 1, 'workspace-sync/test.blob'
                    )
                    """
                ),
                {**entry, "sha256": "a" * 64},
            )
            entry["entry_id"] = uuid4()
            entry["relative_path"] = "SRC/Model.py"
            with pytest.raises(IntegrityError), connection.begin_nested():
                connection.execute(
                    text(
                        """
                            INSERT INTO workspace_snapshot_entries (
                              id, snapshot_id, ordinal, relative_path, casefolded_path_key,
                              sha256, size_bytes, blob_key
                            ) VALUES (
                              :entry_id, :snapshot_id, 1, :relative_path,
                              :casefolded_path_key, :sha256, 1, 'workspace-sync/test-2.blob'
                            )
                            """
                    ),
                    {**entry, "sha256": "a" * 64},
                )

            lease_id = uuid4()
            connection.execute(
                text(
                    """
                    INSERT INTO workspace_run_leases (
                      id, workspace_id, workspace_binding_id, workspace_binding_version,
                      snapshot_id, thread_id, run_id, state
                    ) VALUES (
                      :lease_id, :workspace_id, :binding_id, 1, :snapshot_id,
                      :thread_id, :run_id, 'staging'
                    )
                    """
                ),
                {
                    "lease_id": lease_id,
                    "workspace_id": workspace_id,
                    "binding_id": binding_id,
                    "snapshot_id": snapshot_id,
                    "thread_id": uuid4(),
                    "run_id": uuid4(),
                },
            )
            changeset_id = uuid4()
            connection.execute(
                text(
                    """
                    INSERT INTO workspace_changesets (
                      id, workspace_id, workspace_binding_id, workspace_binding_version,
                      lease_id, snapshot_id, sandbox_generation, state
                    ) VALUES (
                      :changeset_id, :workspace_id, :binding_id, 1, :lease_id,
                      :snapshot_id, 1, 'staging'
                    )
                    """
                ),
                {
                    "changeset_id": changeset_id,
                    "workspace_id": workspace_id,
                    "binding_id": binding_id,
                    "lease_id": lease_id,
                    "snapshot_id": snapshot_id,
                },
            )
            with pytest.raises(IntegrityError), connection.begin_nested():
                connection.execute(
                    text(
                        """
                            INSERT INTO workspace_changes (
                              id, changeset_id, ordinal, client_operation_id, kind,
                              relative_path, casefolded_path_key, result_sha256,
                              result_size_bytes
                            ) VALUES (
                              :change_id, :changeset_id, 0, :operation_id, 'delete',
                              'src/model.py', 'src/model.py', :sha256, 1
                            )
                            """
                    ),
                    {
                        "change_id": uuid4(),
                        "changeset_id": changeset_id,
                        "operation_id": uuid4(),
                        "sha256": "b" * 64,
                    },
                )
    finally:
        engine.dispose()
