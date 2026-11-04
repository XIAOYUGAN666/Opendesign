"""Bind new overlay stages to their exact physical execution lease."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0011_task_overlay_stage_lease"
down_revision = "0010_knowledge_revision_model"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Historical stages have no verifiable physical lease: retain NULL, never guess.
    op.add_column(
        "workspace_task_overlay_stages",
        sa.Column("lease_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "workspace_task_overlay_stages_lease_fk",
        "workspace_task_overlay_stages",
        "workspace_run_leases",
        ["lease_id"],
        ["id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "workspace_task_overlay_stages_lease_fk",
        "workspace_task_overlay_stages",
        type_="foreignkey",
    )
    op.drop_column("workspace_task_overlay_stages", "lease_id")
