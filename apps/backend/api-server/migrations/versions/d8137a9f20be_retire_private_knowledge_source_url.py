"""Remove obsolete provider recrawl URL storage.

Revision ID: d8137a9f20be
Revises: b29f610ac843
"""

import sqlalchemy as sa
from alembic import op

revision = "d8137a9f20be"
down_revision = "b29f610ac843"
branch_labels = None
depends_on = None

_TABLE = "knowledge_ingestion_jobs"
_CONSTRAINT = "knowledge_ingestion_jobs_terminal_url_cleared"


def upgrade() -> None:
    op.drop_constraint(_CONSTRAINT, _TABLE, type_="check")
    op.drop_column(_TABLE, "full_source_url_private")


def downgrade() -> None:
    op.add_column(_TABLE, sa.Column("full_source_url_private", sa.Text(), nullable=True))
    op.create_check_constraint(
        _CONSTRAINT, _TABLE, "terminal_at IS NULL OR full_source_url_private IS NULL"
    )
