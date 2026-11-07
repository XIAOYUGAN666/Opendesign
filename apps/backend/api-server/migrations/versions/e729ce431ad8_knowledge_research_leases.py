"""Persist scoped, expiring research snapshots.

Revision ID: e729ce431ad8
Revises: d8137a9f20be
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "e729ce431ad8"
down_revision = "d8137a9f20be"
branch_labels = None
depends_on = None

_TABLE = "knowledge_research_leases"


def upgrade() -> None:
    op.create_table(
        _TABLE,
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("principal", sa.String(32), nullable=False),
        sa.Column(
            "generation_id",
            sa.Uuid(),
            sa.ForeignKey("knowledge_index_generations.id", ondelete="RESTRICT"),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("snapshot_json", JSONB(), nullable=False),
        sa.CheckConstraint(
            "principal = 'agent-internal'", name="knowledge_research_lease_principal"
        ),
        sa.CheckConstraint(
            "jsonb_typeof(snapshot_json) = 'object'", name="knowledge_research_lease_snapshot"
        ),
    )
    op.create_index("knowledge_research_lease_expiry_idx", _TABLE, ["expires_at"])
    op.create_index("knowledge_research_lease_generation_idx", _TABLE, ["generation_id"])


def downgrade() -> None:
    op.drop_table(_TABLE)
