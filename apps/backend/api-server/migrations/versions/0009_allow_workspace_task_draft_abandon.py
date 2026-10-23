"""Retain exact task draft abandonment and its bounded private cleanup receipt."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0009_task_draft_abandon"
down_revision = "0008_unify_workspace_identity"
branch_labels = None
depends_on = None

TABLE = "workspace_task_overlay_stages"


def upgrade() -> None:
    op.add_column(
        TABLE, sa.Column("abandoned_blob_keys", postgresql.JSONB(none_as_null=True), nullable=True)
    )
    op.drop_constraint(f"{TABLE}_state_check", TABLE, type_="check")
    op.drop_constraint(f"{TABLE}_sealed_at_check", TABLE, type_="check")
    op.create_check_constraint(
        f"{TABLE}_state_check", TABLE, "state IN ('staging', 'sealed', 'abandoned')"
    )
    op.create_check_constraint(
        f"{TABLE}_sealed_at_check",
        TABLE,
        "(state = 'staging' AND sealed_at IS NULL) OR "
        "(state IN ('sealed', 'abandoned') AND sealed_at IS NOT NULL)",
    )
    op.create_check_constraint(
        f"{TABLE}_abandon_receipt_check",
        TABLE,
        "abandoned_blob_keys IS NULL OR "
        "(state = 'abandoned' AND jsonb_typeof(abandoned_blob_keys) = 'array')",
    )


def downgrade() -> None:
    # Reinstating the old constraint fails closed if terminal receipts still exist.
    op.drop_constraint(f"{TABLE}_state_check", TABLE, type_="check")
    op.create_check_constraint(f"{TABLE}_state_check", TABLE, "state IN ('staging', 'sealed')")
    op.drop_constraint(f"{TABLE}_sealed_at_check", TABLE, type_="check")
    op.create_check_constraint(
        f"{TABLE}_sealed_at_check",
        TABLE,
        "(state = 'staging' AND sealed_at IS NULL) OR (state = 'sealed' AND sealed_at IS NOT NULL)",
    )
    op.drop_constraint(f"{TABLE}_abandon_receipt_check", TABLE, type_="check")
    op.drop_column(TABLE, "abandoned_blob_keys")
