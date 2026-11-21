"""Persist selected library compilation templates and frozen job settings."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "660d0df07ff6"
down_revision = "47e22c56cdf9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "knowledge_bases",
        sa.Column(
            "compilation_plan",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.add_column("knowledge_ingestion_jobs", sa.Column("compilation_plan", postgresql.JSONB()))


def downgrade() -> None:
    op.drop_column("knowledge_ingestion_jobs", "compilation_plan")
    op.drop_column("knowledge_bases", "compilation_plan")
