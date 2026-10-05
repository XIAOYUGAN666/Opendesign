"""Create conversation-scoped workspace tasks and private overlays.

Revision ID: 0006_create_workspace_tasks
Revises: 0005_create_knowledge_records
Create Date: 2026-09-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_create_workspace_tasks"
down_revision: str | Sequence[str] | None = "0005_create_knowledge_records"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index(
        "workspace_run_leases_one_nonterminal_project_unique",
        table_name="workspace_run_leases",
    )
    op.create_index(
        "workspace_run_leases_one_active_thread_unique",
        "workspace_run_leases",
        ["project_id", "thread_id"],
        unique=True,
        postgresql_where=sa.text(
            "state IN ('preparing', 'active', 'staging', 'applying', 'recovery_required')"
        ),
    )
    op.create_table(
        "workspace_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_binding_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_binding_version", sa.Integer(), nullable=False),
        sa.Column("thread_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("base_snapshot_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("overlay_version", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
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
            "workspace_binding_version > 0", name="workspace_tasks_binding_version_positive"
        ),
        sa.CheckConstraint(
            "overlay_version >= 0", name="workspace_tasks_overlay_version_nonnegative"
        ),
        sa.CheckConstraint("expires_at > created_at", name="workspace_tasks_expiry_after_creation"),
        sa.ForeignKeyConstraint(
            ["base_snapshot_id"],
            ["workspace_snapshots.id"],
            name="workspace_tasks_base_snapshot_fk",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="workspace_tasks_project_fk",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_binding_id", "project_id"],
            ["workspace_bindings.id", "workspace_bindings.project_id"],
            name="workspace_tasks_binding_project_fk",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="workspace_tasks_pkey"),
        sa.UniqueConstraint(
            "project_id",
            "thread_id",
            "workspace_binding_version",
            name="workspace_tasks_project_thread_binding_unique",
        ),
    )
    op.create_index("workspace_tasks_expiry_idx", "workspace_tasks", ["expires_at"])

    op.create_table(
        "workspace_task_overlay_entries",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("relative_path", sa.String(length=1024), nullable=False),
        sa.Column("casefolded_path_key", sa.String(length=1024), nullable=False),
        sa.Column("change_kind", sa.String(length=16), nullable=False),
        sa.Column("baseline_sha256", sa.String(length=64), nullable=True),
        sa.Column("result_sha256", sa.String(length=64), nullable=True),
        sa.Column("result_size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("blob_key", sa.String(length=512), nullable=True),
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
            "change_kind IN ('add', 'modify', 'delete')",
            name="workspace_task_overlay_entries_kind_check",
        ),
        sa.CheckConstraint(
            "(change_kind = 'add' AND baseline_sha256 IS NULL) OR "
            "(change_kind IN ('modify', 'delete') AND baseline_sha256 IS NOT NULL)",
            name="workspace_task_overlay_entries_baseline_by_kind",
        ),
        sa.CheckConstraint(
            "(change_kind = 'delete' AND result_sha256 IS NULL AND result_size_bytes IS NULL "
            "AND blob_key IS NULL) OR "
            "(change_kind IN ('add', 'modify') AND result_sha256 IS NOT NULL "
            "AND result_size_bytes IS NOT NULL AND blob_key IS NOT NULL)",
            name="workspace_task_overlay_entries_result_by_kind",
        ),
        sa.CheckConstraint(
            "result_size_bytes IS NULL OR result_size_bytes >= 0",
            name="workspace_task_overlay_entries_size_nonnegative",
        ),
        sa.CheckConstraint(
            "baseline_sha256 IS NULL OR char_length(baseline_sha256) = 64",
            name="workspace_task_overlay_entries_baseline_sha256",
        ),
        sa.CheckConstraint(
            "result_sha256 IS NULL OR char_length(result_sha256) = 64",
            name="workspace_task_overlay_entries_result_sha256",
        ),
        sa.CheckConstraint(
            "char_length(relative_path) <= 1024",
            name="workspace_task_overlay_entries_path_length",
        ),
        sa.CheckConstraint(
            "char_length(casefolded_path_key) <= 1024",
            name="workspace_task_overlay_entries_casefolded_path_length",
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["workspace_tasks.id"],
            name="workspace_task_overlay_entries_task_fk",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="workspace_task_overlay_entries_pkey"),
        sa.UniqueConstraint(
            "task_id", "relative_path", name="workspace_task_overlay_entries_path_unique"
        ),
        sa.UniqueConstraint(
            "task_id",
            "casefolded_path_key",
            name="workspace_task_overlay_entries_casefolded_path_unique",
        ),
    )

    op.create_table(
        "workspace_task_overlay_stages",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("expected_overlay_version", sa.Integer(), nullable=False),
        sa.Column("logical_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("interrupt_id", sa.String(length=128), nullable=True),
        sa.Column("interrupt_key", sa.String(length=128), server_default=sa.text("''"), nullable=False),
        sa.Column("body_sha256", sa.String(length=64), nullable=False),
        sa.Column("state", sa.String(length=16), server_default=sa.text("'staging'"), nullable=False),
        sa.Column("sealed_at", sa.DateTime(timezone=True), nullable=True),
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
            "expected_overlay_version >= 0",
            name="workspace_task_overlay_stages_version_nonnegative",
        ),
        sa.CheckConstraint(
            "char_length(body_sha256) = 64",
            name="workspace_task_overlay_stages_body_sha256",
        ),
        sa.CheckConstraint(
            "state IN ('staging', 'sealed')",
            name="workspace_task_overlay_stages_state_check",
        ),
        sa.CheckConstraint(
            "(state = 'staging' AND sealed_at IS NULL) OR "
            "(state = 'sealed' AND sealed_at IS NOT NULL)",
            name="workspace_task_overlay_stages_sealed_at_check",
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["workspace_tasks.id"],
            name="workspace_task_overlay_stages_task_fk",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="workspace_task_overlay_stages_pkey"),
        sa.UniqueConstraint(
            "task_id",
            "logical_run_id",
            "interrupt_key",
            "expected_overlay_version",
            name="workspace_task_overlay_stages_idempotency_unique",
        ),
    )

    op.create_table(
        "workspace_task_overlay_stage_operations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("stage_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("client_operation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("relative_path", sa.String(length=1024), nullable=False),
        sa.Column("casefolded_path_key", sa.String(length=1024), nullable=False),
        sa.Column("baseline_sha256", sa.String(length=64), nullable=True),
        sa.Column("result_sha256", sa.String(length=64), nullable=True),
        sa.Column("result_size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("blob_key", sa.String(length=512), nullable=True),
        sa.CheckConstraint(
            "ordinal >= 0", name="workspace_task_overlay_stage_operations_ordinal_nonnegative"
        ),
        sa.CheckConstraint(
            "kind IN ('add', 'modify', 'delete')",
            name="workspace_task_overlay_stage_operations_kind_check",
        ),
        sa.CheckConstraint(
            "(kind = 'add' AND baseline_sha256 IS NULL) OR "
            "(kind IN ('modify', 'delete') AND baseline_sha256 IS NOT NULL)",
            name="workspace_task_overlay_stage_operations_baseline_by_kind",
        ),
        sa.CheckConstraint(
            "(kind = 'delete' AND result_sha256 IS NULL AND result_size_bytes IS NULL) OR "
            "(kind IN ('add', 'modify') AND result_sha256 IS NOT NULL "
            "AND result_size_bytes IS NOT NULL AND result_size_bytes >= 0)",
            name="workspace_task_overlay_stage_operations_result_by_kind",
        ),
        sa.CheckConstraint(
            "baseline_sha256 IS NULL OR char_length(baseline_sha256) = 64",
            name="workspace_task_overlay_stage_operations_baseline_sha256",
        ),
        sa.CheckConstraint(
            "result_sha256 IS NULL OR char_length(result_sha256) = 64",
            name="workspace_task_overlay_stage_operations_result_sha256",
        ),
        sa.CheckConstraint(
            "char_length(relative_path) <= 1024",
            name="workspace_task_overlay_stage_operations_path_length",
        ),
        sa.CheckConstraint(
            "char_length(casefolded_path_key) <= 1024",
            name="workspace_task_overlay_stage_operations_casefolded_path_length",
        ),
        sa.ForeignKeyConstraint(
            ["stage_id"],
            ["workspace_task_overlay_stages.id"],
            name="workspace_task_overlay_stage_operations_stage_fk",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="workspace_task_overlay_stage_operations_pkey"),
        sa.UniqueConstraint(
            "stage_id",
            "client_operation_id",
            name="workspace_task_overlay_stage_operations_client_operation_unique",
        ),
        sa.UniqueConstraint(
            "stage_id", "ordinal", name="workspace_task_overlay_stage_operations_ordinal_unique"
        ),
        sa.UniqueConstraint(
            "stage_id",
            "relative_path",
            name="workspace_task_overlay_stage_operations_path_unique",
        ),
        sa.UniqueConstraint(
            "stage_id",
            "casefolded_path_key",
            name="workspace_task_overlay_stage_operations_casefolded_path_unique",
        ),
    )


def downgrade() -> None:
    op.drop_table("workspace_task_overlay_stage_operations")
    op.drop_table("workspace_task_overlay_stages")
    op.drop_table("workspace_task_overlay_entries")
    op.drop_index("workspace_tasks_expiry_idx", table_name="workspace_tasks")
    op.drop_table("workspace_tasks")
    op.drop_index(
        "workspace_run_leases_one_active_thread_unique",
        table_name="workspace_run_leases",
    )
    op.create_index(
        "workspace_run_leases_one_nonterminal_project_unique",
        "workspace_run_leases",
        ["project_id"],
        unique=True,
        postgresql_where=sa.text("state NOT IN ('completed', 'aborted')"),
    )
