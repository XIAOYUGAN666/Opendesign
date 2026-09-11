"""Allow a lease that failed before snapshot capture to release its lock.

Revision ID: 0004_allow_pre_snapshot_abort
Revises: 0003_workspace_sync_records
Create Date: 2026-09-11
"""

from collections.abc import Sequence

from alembic import op


revision: str = "0004_allow_pre_snapshot_abort"
down_revision: str | Sequence[str] | None = "0003_workspace_sync_records"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint(
        "workspace_run_leases_snapshot_required_after_preparing",
        "workspace_run_leases",
        type_="check",
    )
    op.create_check_constraint(
        "workspace_run_leases_snapshot_required_after_preparing",
        "workspace_run_leases",
        "snapshot_id IS NOT NULL OR state IN ('preparing', 'aborted')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "workspace_run_leases_snapshot_required_after_preparing",
        "workspace_run_leases",
        type_="check",
    )
    op.create_check_constraint(
        "workspace_run_leases_snapshot_required_after_preparing",
        "workspace_run_leases",
        "snapshot_id IS NOT NULL OR state = 'preparing'",
    )
