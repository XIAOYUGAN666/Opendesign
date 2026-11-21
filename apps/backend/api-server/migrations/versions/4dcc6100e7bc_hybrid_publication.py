"""Journal hybrid index writes and persist knowledge publication changes."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "4dcc6100e7bc"
down_revision = "9814f7ec3720"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("knowledge_documents", sa.Column("withdrawn_revision_id", postgresql.UUID()))
    op.add_column(
        "knowledge_index_projections",
        sa.Column("confirmed", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "knowledge_index_projections",
        sa.Column("cleanup_pending", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column("knowledge_index_projections", sa.Column("write_operation_id", postgresql.UUID()))
    op.create_table(
        "knowledge_compilation_changes",
        sa.Column("id", postgresql.UUID(), primary_key=True),
        sa.Column(
            "knowledge_base_id",
            postgresql.UUID(),
            sa.ForeignKey("knowledge_bases.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("document_id", postgresql.UUID(), nullable=False),
        sa.Column("previous_revision_id", postgresql.UUID()),
        sa.Column("canonical_revision_id", postgresql.UUID()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_table(
        "knowledge_citation_retention",
        sa.Column(
            "canonical_revision_id",
            postgresql.UUID(),
            sa.ForeignKey("knowledge_canonical_revisions.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )


def downgrade() -> None:
    op.drop_table("knowledge_citation_retention")
    op.drop_table("knowledge_compilation_changes")
    op.drop_column("knowledge_index_projections", "cleanup_pending")
    op.drop_column("knowledge_index_projections", "write_operation_id")
    op.drop_column("knowledge_index_projections", "confirmed")
    op.drop_column("knowledge_documents", "withdrawn_revision_id")
