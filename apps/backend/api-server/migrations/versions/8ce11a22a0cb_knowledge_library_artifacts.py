"""Persist library compilation contributions, publication history, and dependencies."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "8ce11a22a0cb"
down_revision = "4dcc6100e7bc"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("knowledge_compilation_changes", sa.Column("processed_at", sa.DateTime(timezone=True)))
    op.create_index(
        "knowledge_compilation_pending", "knowledge_compilation_changes",
        ["knowledge_base_id", "created_at"], postgresql_where=sa.text("processed_at IS NULL"),
    )
    op.create_table(
        "knowledge_library_contributions",
        sa.Column("canonical_revision_id", postgresql.UUID(), sa.ForeignKey("knowledge_canonical_revisions.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("knowledge_base_id", postgresql.UUID(), sa.ForeignKey("knowledge_bases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
    )
    op.create_index("knowledge_library_contribution_key", "knowledge_library_contributions", ["knowledge_base_id", "key"])
    op.create_table(
        "knowledge_library_artifacts",
        sa.Column("id", postgresql.UUID(), primary_key=True),
        sa.Column("knowledge_base_id", postgresql.UUID(), sa.ForeignKey("knowledge_bases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("key", sa.String(64), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("title", sa.String(400), nullable=False),
        sa.Column("slug", sa.String(200)),
        sa.Column("origin", sa.String(16), nullable=False),
        sa.Column("note", sa.Text()),
        sa.Column("previous_id", postgresql.UUID()),
        sa.Column("content", postgresql.JSONB(), nullable=False),
        sa.Column("collection", sa.String(100), nullable=False),
        sa.Column("encoding_id", sa.String(64), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("cleanup_pending", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("published_at", sa.DateTime(timezone=True)),
    )
    op.create_index("knowledge_library_artifact_history", "knowledge_library_artifacts", ["knowledge_base_id", "key", "created_at"])
    op.create_index("knowledge_library_artifact_one_active", "knowledge_library_artifacts", ["knowledge_base_id", "key"], unique=True, postgresql_where=sa.text("active"))
    op.create_table(
        "knowledge_library_dependencies",
        sa.Column("artifact_id", postgresql.UUID(), sa.ForeignKey("knowledge_library_artifacts.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("canonical_revision_id", postgresql.UUID(), sa.ForeignKey("knowledge_canonical_revisions.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("source_revision_id", postgresql.UUID(), nullable=False),
    )
    op.create_index("knowledge_library_dependency_revision", "knowledge_library_dependencies", ["canonical_revision_id"])


def downgrade() -> None:
    op.drop_table("knowledge_library_dependencies")
    op.drop_table("knowledge_library_artifacts")
    op.drop_table("knowledge_library_contributions")
    op.drop_index("knowledge_compilation_pending", table_name="knowledge_compilation_changes")
    op.drop_column("knowledge_compilation_changes", "processed_at")
