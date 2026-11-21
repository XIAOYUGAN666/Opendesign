"""Persist library defaults, document overrides and frozen job chunking plans."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "927e5e6ba073"
down_revision = "19c739e21a48"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "knowledge_bases",
        sa.Column("chunk_template", sa.String(32), nullable=False, server_default="general"),
    )
    op.add_column("knowledge_documents", sa.Column("chunk_template", sa.String(32)))
    op.add_column("knowledge_ingestion_jobs", sa.Column("chunking_plan", JSONB))


def downgrade() -> None:
    op.drop_column("knowledge_ingestion_jobs", "chunking_plan")
    op.drop_column("knowledge_documents", "chunk_template")
    op.drop_column("knowledge_bases", "chunk_template")
