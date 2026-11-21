"""Store library vector profiles and confirmed Qdrant projection receipts."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "9814f7ec3720"
down_revision = "660d0df07ff6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "knowledge_bases",
        sa.Column(
            "index_profile",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.create_table(
        "knowledge_index_projections",
        sa.Column(
            "canonical_revision_id",
            postgresql.UUID(),
            sa.ForeignKey(
                "knowledge_canonical_revisions.id",
                ondelete="CASCADE",
            ),
            primary_key=True,
        ),
        sa.Column("encoding_id", sa.String(64), primary_key=True),
        sa.Column("metadata_revision", sa.Integer(), primary_key=True),
        sa.Column("collection", sa.String(100), nullable=False),
        sa.Column("point_ids", postgresql.ARRAY(postgresql.UUID(as_uuid=False)), nullable=False),
    )
    op.create_table(
        "knowledge_profile_rebuilds",
        sa.Column("id", postgresql.UUID(), primary_key=True),
        sa.Column(
            "knowledge_base_id",
            postgresql.UUID(),
            sa.ForeignKey("knowledge_bases.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("profile", postgresql.JSONB(), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("error", sa.String(40)),
    )
    op.create_index(
        "knowledge_profile_rebuilds_active_base",
        "knowledge_profile_rebuilds",
        ["knowledge_base_id"],
        unique=True,
        postgresql_where=sa.text("state IN ('queued', 'running')"),
    )


def downgrade() -> None:
    op.drop_table("knowledge_profile_rebuilds")
    op.drop_table("knowledge_index_projections")
    op.drop_column("knowledge_bases", "index_profile")
