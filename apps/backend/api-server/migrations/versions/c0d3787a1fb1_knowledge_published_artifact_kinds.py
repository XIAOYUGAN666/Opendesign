"""Publish the document compilation kinds alongside the index receipt."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "c0d3787a1fb1"
down_revision = "8ce11a22a0cb"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "knowledge_index_projections",
        sa.Column(
            "artifact_kinds", postgresql.ARRAY(sa.String(32)), nullable=False, server_default="{}"
        ),
    )


def downgrade() -> None:
    op.drop_column("knowledge_index_projections", "artifact_kinds")
