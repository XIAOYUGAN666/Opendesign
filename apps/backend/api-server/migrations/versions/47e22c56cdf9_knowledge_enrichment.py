"""Store Transformer settings and independent document metadata edits."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "47e22c56cdf9"
down_revision = "927e5e6ba073"
branch_labels = None
depends_on = None


def upgrade() -> None:
    default = sa.text("'{}'::jsonb")
    op.add_column(
        "knowledge_bases",
        sa.Column("enrichment_plan", postgresql.JSONB(), nullable=False, server_default=default),
    )
    op.add_column(
        "knowledge_documents",
        sa.Column("manual_metadata", postgresql.JSONB(), nullable=False, server_default=default),
    )
    op.add_column(
        "knowledge_documents",
        sa.Column("metadata_revision", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("knowledge_ingestion_jobs", sa.Column("enrichment_plan", postgresql.JSONB()))


def downgrade() -> None:
    op.drop_column("knowledge_ingestion_jobs", "enrichment_plan")
    op.drop_column("knowledge_documents", "metadata_revision")
    op.drop_column("knowledge_documents", "manual_metadata")
    op.drop_column("knowledge_bases", "enrichment_plan")
