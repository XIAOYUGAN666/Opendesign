"""Store verified canonical browse metadata alongside the revision."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "5a19d8bcf06e"
down_revision = "70cf4af592b1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "knowledge_canonical_browse",
        sa.Column(
            "canonical_revision_id",
            UUID(as_uuid=True),
            sa.ForeignKey("knowledge_canonical_revisions.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("payload", JSONB, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("knowledge_canonical_browse")
