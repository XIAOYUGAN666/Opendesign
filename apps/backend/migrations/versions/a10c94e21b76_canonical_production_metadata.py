"""Canonical production ownership and immutable provenance.

Revision ID: a10c94e21b76
Revises: e5d4966e2ece
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a10c94e21b76"
down_revision: str | Sequence[str] | None = "e5d4966e2ece"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "knowledge_source_revisions",
        sa.Column(
            "source_mime_type",
            sa.String(255),
            server_default="application/octet-stream",
            nullable=False,
        ),
    )
    op.add_column(
        "knowledge_source_revisions",
        sa.Column("source_kind", sa.String(24), server_default="local_file", nullable=False),
    )
    op.create_unique_constraint(
        "knowledge_source_document_unique", "knowledge_source_revisions", ["id", "document_id"]
    )
    op.create_unique_constraint(
        "knowledge_source_bytes_unique", "knowledge_source_revisions", ["document_id", "sha256"]
    )
    op.create_check_constraint(
        "knowledge_source_kind_check",
        "knowledge_source_revisions",
        "source_kind IN ('local_file','direct_file_url','web_page')",
    )
    op.add_column("knowledge_canonical_revisions", sa.Column("document_id", sa.UUID()))
    op.add_column("knowledge_canonical_revisions", sa.Column("revision_number", sa.Integer()))
    op.add_column(
        "knowledge_canonical_revisions", sa.Column("parent_canonical_revision_id", sa.UUID())
    )
    op.add_column("knowledge_canonical_revisions", sa.Column("mutation_id", sa.UUID()))
    # Existing immutable identities receive only ownership/ordinal metadata during DDL.
    op.execute("ALTER TABLE knowledge_canonical_revisions DISABLE TRIGGER immutable_identity")
    op.execute("""
        WITH numbered AS (
            SELECT c.id,s.document_id,row_number() OVER (
                PARTITION BY s.document_id ORDER BY c.created_at,c.id) AS ordinal
            FROM knowledge_canonical_revisions c JOIN knowledge_source_revisions s
            ON s.id=c.source_revision_id)
        UPDATE knowledge_canonical_revisions c SET document_id=n.document_id,
            revision_number=n.ordinal FROM numbered n WHERE c.id=n.id
    """)
    op.execute("ALTER TABLE knowledge_canonical_revisions ENABLE TRIGGER immutable_identity")
    op.alter_column("knowledge_canonical_revisions", "document_id", nullable=False)
    op.alter_column("knowledge_canonical_revisions", "revision_number", nullable=False)
    op.create_unique_constraint(
        "knowledge_canonical_document_unique",
        "knowledge_canonical_revisions",
        ["id", "document_id"],
    )
    op.create_unique_constraint(
        "knowledge_canonical_ordinal_unique",
        "knowledge_canonical_revisions",
        ["document_id", "revision_number"],
    )
    op.create_foreign_key(
        "knowledge_canonical_source_document_fk",
        "knowledge_canonical_revisions",
        "knowledge_source_revisions",
        ["source_revision_id", "document_id"],
        ["id", "document_id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "knowledge_canonical_parent_document_fk",
        "knowledge_canonical_revisions",
        "knowledge_canonical_revisions",
        ["parent_canonical_revision_id", "document_id"],
        ["id", "document_id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "knowledge_canonical_ordinal_positive",
        "knowledge_canonical_revisions",
        "revision_number > 0",
    )
    op.create_check_constraint(
        "knowledge_canonical_no_self_parent",
        "knowledge_canonical_revisions",
        "parent_canonical_revision_id IS NULL OR parent_canonical_revision_id <> id",
    )
    # Allocate under the same document lock for every insertion, including direct SQL.
    op.execute("""
        CREATE FUNCTION knowledge_allocate_canonical_ordinal() RETURNS trigger
        LANGUAGE plpgsql AS $$ DECLARE source_document uuid; BEGIN
            SELECT document_id INTO source_document FROM knowledge_source_revisions
                WHERE id=NEW.source_revision_id;
            IF NEW.document_id IS NULL THEN NEW.document_id := source_document; END IF;
            PERFORM id FROM knowledge_documents WHERE id=NEW.document_id FOR UPDATE;
            IF NEW.revision_number IS NULL THEN
                SELECT COALESCE(max(revision_number),0)+1 INTO NEW.revision_number
                    FROM knowledge_canonical_revisions WHERE document_id=NEW.document_id;
            END IF;
            RETURN NEW;
        END $$
    """)
    op.execute(
        "CREATE TRIGGER canonical_ordinal BEFORE INSERT ON knowledge_canonical_revisions "
        "FOR EACH ROW EXECUTE FUNCTION knowledge_allocate_canonical_ordinal()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER canonical_ordinal ON knowledge_canonical_revisions")
    op.execute("DROP FUNCTION knowledge_allocate_canonical_ordinal()")
    for name in ("knowledge_canonical_no_self_parent", "knowledge_canonical_ordinal_positive"):
        op.drop_constraint(name, "knowledge_canonical_revisions", type_="check")
    for name in (
        "knowledge_canonical_parent_document_fk",
        "knowledge_canonical_source_document_fk",
    ):
        op.drop_constraint(name, "knowledge_canonical_revisions", type_="foreignkey")
    for name in ("knowledge_canonical_ordinal_unique", "knowledge_canonical_document_unique"):
        op.drop_constraint(name, "knowledge_canonical_revisions", type_="unique")
    for name in ("mutation_id", "parent_canonical_revision_id", "revision_number", "document_id"):
        op.drop_column("knowledge_canonical_revisions", name)
    op.drop_constraint("knowledge_source_kind_check", "knowledge_source_revisions", type_="check")
    for name in ("knowledge_source_bytes_unique", "knowledge_source_document_unique"):
        op.drop_constraint(name, "knowledge_source_revisions", type_="unique")
    op.drop_column("knowledge_source_revisions", "source_kind")
    op.drop_column("knowledge_source_revisions", "source_mime_type")
