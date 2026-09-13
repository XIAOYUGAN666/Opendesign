"""Create bounded Workspace sync aggregate records.

Revision ID: 0003_workspace_sync_records
Revises: 0002_project_unavailable
Create Date: 2026-09-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_workspace_sync_records"
down_revision: str | Sequence[str] | None = "0002_project_unavailable"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "workspace_bindings",
        sa.Column("workspace_revision", sa.BigInteger(), server_default="1", nullable=False),
    )
    op.create_check_constraint(
        "workspace_bindings_workspace_revision_positive",
        "workspace_bindings",
        "workspace_revision > 0",
    )
    op.execute(
        """
        CREATE FUNCTION workspace_bindings_prevent_workspace_revision_decrement()
        RETURNS trigger AS $$
        BEGIN
          IF NEW.workspace_revision < OLD.workspace_revision THEN
            RAISE EXCEPTION 'workspace_revision cannot decrease';
          END IF;
          RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER workspace_bindings_workspace_revision_no_decrement
        BEFORE UPDATE OF workspace_revision ON workspace_bindings
        FOR EACH ROW EXECUTE FUNCTION workspace_bindings_prevent_workspace_revision_decrement()
        """
    )
    op.create_table(
        "workspace_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_binding_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_binding_version", sa.Integer(), nullable=False),
        sa.Column("workspace_revision", sa.BigInteger(), nullable=False),
        sa.Column("sync_policy_version", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("manifest_digest", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("committed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "workspace_binding_version > 0", name="workspace_snapshots_binding_version_positive"
        ),
        sa.CheckConstraint(
            "workspace_revision > 0", name="workspace_snapshots_workspace_revision_positive"
        ),
        sa.CheckConstraint(
            "sync_policy_version > 0", name="workspace_snapshots_sync_policy_version_positive"
        ),
        sa.CheckConstraint(
            "state IN ('capturing', 'committed', 'invalidated')",
            name="workspace_snapshots_state_check",
        ),
        sa.CheckConstraint(
            "char_length(manifest_digest) = 64", name="workspace_snapshots_manifest_digest_sha256"
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="workspace_snapshots_project_fk",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_binding_id"],
            ["workspace_bindings.id"],
            name="workspace_snapshots_binding_fk",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="workspace_snapshots_pkey"),
    )
    op.create_table(
        "workspace_snapshot_entries",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("snapshot_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("relative_path", sa.String(length=1024), nullable=False),
        sa.Column("casefolded_path_key", sa.String(length=1024), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("blob_key", sa.String(length=512), nullable=True),
        sa.CheckConstraint("ordinal >= 0", name="workspace_snapshot_entries_ordinal_nonnegative"),
        sa.CheckConstraint("size_bytes >= 0", name="workspace_snapshot_entries_size_nonnegative"),
        sa.CheckConstraint("char_length(sha256) = 64", name="workspace_snapshot_entries_sha256"),
        sa.CheckConstraint(
            "char_length(relative_path) <= 1024", name="workspace_snapshot_entries_path_length"
        ),
        sa.CheckConstraint(
            "char_length(casefolded_path_key) <= 1024",
            name="workspace_snapshot_entries_casefolded_path_length",
        ),
        sa.ForeignKeyConstraint(
            ["snapshot_id"],
            ["workspace_snapshots.id"],
            name="workspace_snapshot_entries_snapshot_fk",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="workspace_snapshot_entries_pkey"),
        sa.UniqueConstraint(
            "snapshot_id", "ordinal", name="workspace_snapshot_entries_ordinal_unique"
        ),
        sa.UniqueConstraint(
            "snapshot_id", "relative_path", name="workspace_snapshot_entries_path_unique"
        ),
        sa.UniqueConstraint(
            "snapshot_id",
            "casefolded_path_key",
            name="workspace_snapshot_entries_casefolded_path_unique",
        ),
    )
    op.create_table(
        "workspace_run_leases",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_binding_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_binding_version", sa.Integer(), nullable=False),
        sa.Column("snapshot_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("thread_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sandbox_generation", sa.Integer(), nullable=True),
        sa.Column("state", sa.String(length=20), nullable=False),
        sa.Column("heartbeat_deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "workspace_binding_version > 0", name="workspace_run_leases_binding_version_positive"
        ),
        sa.CheckConstraint(
            "state IN ('preparing', 'active', 'staging', 'applying', 'completed', 'interrupted', 'aborted', 'recovery_required')",
            name="workspace_run_leases_state_check",
        ),
        sa.CheckConstraint(
            "snapshot_id IS NOT NULL OR state = 'preparing'",
            name="workspace_run_leases_snapshot_required_after_preparing",
        ),
        sa.CheckConstraint(
            "sandbox_generation IS NULL OR sandbox_generation > 0",
            name="workspace_run_leases_generation_positive",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="workspace_run_leases_project_fk",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_binding_id"],
            ["workspace_bindings.id"],
            name="workspace_run_leases_binding_fk",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["snapshot_id"],
            ["workspace_snapshots.id"],
            name="workspace_run_leases_snapshot_fk",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="workspace_run_leases_pkey"),
        sa.UniqueConstraint(
            "project_id",
            "thread_id",
            "run_id",
            "workspace_binding_version",
            name="workspace_run_leases_idempotency_unique",
        ),
    )
    op.create_index(
        "workspace_run_leases_one_nonterminal_project_unique",
        "workspace_run_leases",
        ["project_id"],
        unique=True,
        postgresql_where=sa.text("state NOT IN ('completed', 'aborted')"),
    )
    op.create_table(
        "workspace_changesets",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_binding_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_binding_version", sa.Integer(), nullable=False),
        sa.Column("lease_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("snapshot_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sandbox_generation", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(length=20), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "workspace_binding_version > 0", name="workspace_changesets_binding_version_positive"
        ),
        sa.CheckConstraint(
            "sandbox_generation > 0", name="workspace_changesets_generation_positive"
        ),
        sa.CheckConstraint(
            "state IN ('staging', 'ready', 'applying', 'applied', 'conflicted', 'abandoned', 'expired', 'recovery_required')",
            name="workspace_changesets_state_check",
        ),
        sa.CheckConstraint(
            "state NOT IN ('ready', 'conflicted') OR expires_at IS NOT NULL",
            name="workspace_changesets_retention_required",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="workspace_changesets_project_fk",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_binding_id"],
            ["workspace_bindings.id"],
            name="workspace_changesets_binding_fk",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["lease_id"],
            ["workspace_run_leases.id"],
            name="workspace_changesets_lease_fk",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["snapshot_id"],
            ["workspace_snapshots.id"],
            name="workspace_changesets_snapshot_fk",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="workspace_changesets_pkey"),
    )
    op.create_table(
        "workspace_changes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("changeset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("client_operation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("relative_path", sa.String(length=1024), nullable=False),
        sa.Column("casefolded_path_key", sa.String(length=1024), nullable=False),
        sa.Column("baseline_sha256", sa.String(length=64), nullable=True),
        sa.Column("result_sha256", sa.String(length=64), nullable=True),
        sa.Column("result_size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("result_blob_key", sa.String(length=512), nullable=True),
        sa.CheckConstraint("ordinal >= 0", name="workspace_changes_ordinal_nonnegative"),
        sa.CheckConstraint(
            "kind IN ('add', 'modify', 'delete')", name="workspace_changes_kind_check"
        ),
        sa.CheckConstraint(
            "char_length(relative_path) <= 1024", name="workspace_changes_path_length"
        ),
        sa.CheckConstraint(
            "char_length(casefolded_path_key) <= 1024",
            name="workspace_changes_casefolded_path_length",
        ),
        sa.CheckConstraint(
            "(kind = 'add' AND baseline_sha256 IS NULL) OR (kind IN ('modify', 'delete') AND baseline_sha256 IS NOT NULL)",
            name="workspace_changes_baseline_by_kind",
        ),
        sa.CheckConstraint(
            "(kind = 'delete' AND result_sha256 IS NULL AND result_size_bytes IS NULL AND result_blob_key IS NULL) OR (kind IN ('add', 'modify') AND result_sha256 IS NOT NULL AND result_size_bytes IS NOT NULL AND result_size_bytes >= 0)",
            name="workspace_changes_result_by_kind",
        ),
        sa.ForeignKeyConstraint(
            ["changeset_id"],
            ["workspace_changesets.id"],
            name="workspace_changes_changeset_fk",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="workspace_changes_pkey"),
        sa.UniqueConstraint("changeset_id", "ordinal", name="workspace_changes_ordinal_unique"),
        sa.UniqueConstraint(
            "changeset_id", "client_operation_id", name="workspace_changes_client_operation_unique"
        ),
        sa.UniqueConstraint("changeset_id", "relative_path", name="workspace_changes_path_unique"),
        sa.UniqueConstraint(
            "changeset_id", "casefolded_path_key", name="workspace_changes_casefolded_path_unique"
        ),
    )
    op.create_table(
        "workspace_apply_journals",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("changeset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("state", sa.String(length=20), nullable=False),
        sa.Column("committed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recovered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recovery_reason", sa.String(length=100), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "state IN ('preparing', 'applying', 'committed', 'rolling_back', 'recovered', 'recovery_required')",
            name="workspace_apply_journals_state_check",
        ),
        sa.CheckConstraint(
            "state <> 'committed' OR committed_at IS NOT NULL",
            name="workspace_apply_journals_committed_at_required",
        ),
        sa.CheckConstraint(
            "state <> 'recovered' OR recovered_at IS NOT NULL",
            name="workspace_apply_journals_recovered_at_required",
        ),
        sa.CheckConstraint(
            "state <> 'recovery_required' OR recovery_reason IS NOT NULL",
            name="workspace_apply_journals_recovery_reason_required",
        ),
        sa.ForeignKeyConstraint(
            ["changeset_id"],
            ["workspace_changesets.id"],
            name="workspace_apply_journals_changeset_fk",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="workspace_apply_journals_pkey"),
        sa.UniqueConstraint("changeset_id", name="workspace_apply_journals_changeset_unique"),
    )
    op.create_table(
        "workspace_apply_journal_steps",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("journal_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("change_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "ordinal >= 0", name="workspace_apply_journal_steps_ordinal_nonnegative"
        ),
        sa.CheckConstraint(
            "state IN ('prepared', 'applied', 'rolled_back')",
            name="workspace_apply_journal_steps_state_check",
        ),
        sa.CheckConstraint(
            "state <> 'prepared' OR completed_at IS NULL",
            name="workspace_apply_journal_steps_prepared_has_no_completion",
        ),
        sa.CheckConstraint(
            "state = 'prepared' OR completed_at IS NOT NULL",
            name="workspace_apply_journal_steps_terminal_completion_required",
        ),
        sa.ForeignKeyConstraint(
            ["journal_id"],
            ["workspace_apply_journals.id"],
            name="workspace_apply_journal_steps_journal_fk",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["change_id"],
            ["workspace_changes.id"],
            name="workspace_apply_journal_steps_change_fk",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="workspace_apply_journal_steps_pkey"),
        sa.UniqueConstraint(
            "journal_id", "ordinal", name="workspace_apply_journal_steps_ordinal_unique"
        ),
        sa.UniqueConstraint(
            "journal_id", "change_id", name="workspace_apply_journal_steps_change_unique"
        ),
    )


def downgrade() -> None:
    op.drop_table("workspace_apply_journal_steps")
    op.drop_table("workspace_apply_journals")
    op.drop_table("workspace_changes")
    op.drop_table("workspace_changesets")
    op.drop_index(
        "workspace_run_leases_one_nonterminal_project_unique", table_name="workspace_run_leases"
    )
    op.drop_table("workspace_run_leases")
    op.drop_table("workspace_snapshot_entries")
    op.drop_table("workspace_snapshots")
    op.execute(
        "DROP TRIGGER workspace_bindings_workspace_revision_no_decrement ON workspace_bindings"
    )
    op.execute("DROP FUNCTION workspace_bindings_prevent_workspace_revision_decrement()")
    op.drop_constraint(
        "workspace_bindings_workspace_revision_positive", "workspace_bindings", type_="check"
    )
    op.drop_column("workspace_bindings", "workspace_revision")
