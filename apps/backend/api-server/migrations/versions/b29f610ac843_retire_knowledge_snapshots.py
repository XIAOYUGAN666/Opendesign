"""Retire development knowledge snapshots; retain source/canonical/generation owners.

Revision ID: b29f610ac843
Revises: a10c94e21b76
"""

import sqlalchemy as sa
from alembic import op

revision = "b29f610ac843"
down_revision = "a10c94e21b76"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Lock before preflight: an old writer cannot insert after the empty check.
    op.execute(
        "LOCK TABLE knowledge_document_versions, knowledge_chunk_versions, "
        "knowledge_ingestion_jobs, knowledge_mutations, knowledge_documents, knowledge_bases, "
        "knowledge_deletion_jobs IN ACCESS EXCLUSIVE MODE"
    )
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (
                SELECT 1 FROM knowledge_document_versions v
                JOIN knowledge_documents d ON d.id=v.document_id
                WHERE d.state <> 'deleted' OR NOT EXISTS (
                    SELECT 1 FROM knowledge_deletion_jobs j
                    WHERE j.knowledge_base_id=d.knowledge_base_id AND j.state='deleted'
                      AND j.metadata_finalized AND j.qdrant_deleted AND j.artifacts_deleted
                      AND (j.document_id=d.id OR j.target_kind='knowledge_base')
                      AND j.target_version_ids_json @> jsonb_build_array(v.id::text)
                )
            ) THEN
                RAISE EXCEPTION 'knowledge snapshot retirement requires approved completed deletion receipts';
            END IF;
            IF EXISTS (
                SELECT 1 FROM knowledge_mutations m JOIN knowledge_documents d ON d.id=m.document_id
                WHERE (m.command_json ? 'patch' OR m.command_json ? 'create')
                  AND (d.state <> 'deleted' OR NOT EXISTS (
                    SELECT 1 FROM knowledge_deletion_jobs j
                    WHERE j.knowledge_base_id=d.knowledge_base_id AND j.state='deleted'
                      AND j.metadata_finalized AND j.qdrant_deleted AND j.artifacts_deleted
                      AND (j.document_id=d.id OR j.target_kind='knowledge_base')))
            ) THEN
                RAISE EXCEPTION 'knowledge mutation content requires approved completed deletion receipts';
            END IF;
            IF EXISTS (SELECT 1 FROM knowledge_ingestion_jobs WHERE terminal_at IS NULL)
               OR EXISTS (SELECT 1 FROM knowledge_mutations WHERE state IN ('queued','running')) THEN
                RAISE EXCEPTION 'knowledge snapshot retirement requires stopped writers';
            END IF;
        END $$
    """)
    # Drop retired content payloads only in the proven completed-deletion scope.
    # Keep command digest, revision expectations, IDs and outcome receipts for audit.
    op.execute("""
        UPDATE knowledge_mutations SET command_json=jsonb_build_object(
            'scope','retired_chunk_revision','action',command_json->'action')
        WHERE command_json ? 'patch' OR command_json ? 'create'
    """)
    # Historical completed receipts remain UUID audit facts, without retired FKs.
    connection = op.get_bind()
    for table in ("knowledge_documents", "knowledge_ingestion_jobs", "knowledge_mutations"):
        for fk in sa.inspect(connection).get_foreign_keys(table):
            if fk["referred_table"] == "knowledge_document_versions":
                op.drop_constraint(fk["name"], table, type_="foreignkey")
    op.drop_column("knowledge_documents", "current_version_id")
    op.alter_column(
        "knowledge_ingestion_jobs", "version_id", new_column_name="terminal_version_receipt_id"
    )
    op.alter_column(
        "knowledge_mutations", "candidate_version_id", new_column_name="terminal_version_receipt_id"
    )
    op.drop_table("knowledge_chunk_versions")
    op.drop_table("knowledge_document_versions")
    op.drop_table("knowledge_chunk_identities")
    op.drop_constraint(
        "knowledge_ingestion_jobs_document_fk", "knowledge_ingestion_jobs", type_="foreignkey"
    )
    op.create_foreign_key(
        "knowledge_ingestion_jobs_document_fk",
        "knowledge_ingestion_jobs",
        "knowledge_documents",
        ["document_id", "knowledge_base_id"],
        ["id", "knowledge_base_id"],
        ondelete="RESTRICT",
    )
    for name in ("source_revision_id", "candidate_canonical_id"):
        op.add_column("knowledge_ingestion_jobs", sa.Column(name, sa.UUID()))
    op.create_foreign_key(
        "knowledge_ingestion_jobs_source_fk",
        "knowledge_ingestion_jobs",
        "knowledge_source_revisions",
        ["source_revision_id", "document_id"],
        ["id", "document_id"],
        ondelete="RESTRICT",
    )
    for name in ("expected_canonical_id", "candidate_canonical_id"):
        op.add_column("knowledge_mutations", sa.Column(name, sa.UUID()))
    op.create_foreign_key(
        "knowledge_mutations_expected_canonical_fk",
        "knowledge_mutations",
        "knowledge_canonical_revisions",
        ["expected_canonical_id", "document_id"],
        ["id", "document_id"],
        ondelete="RESTRICT",
    )
    table = "knowledge_generation_canonical_revisions"
    op.add_column(table, sa.Column("document_id", sa.UUID()))
    # This is ownership metadata, not a mapping/content mutation.
    op.execute(f"ALTER TABLE {table} DISABLE TRIGGER sealed_generation_mapping")
    op.execute(
        f"UPDATE {table} m SET document_id=c.document_id "
        "FROM knowledge_canonical_revisions c WHERE c.id=m.canonical_revision_id"
    )
    op.execute(f"ALTER TABLE {table} ENABLE TRIGGER sealed_generation_mapping")
    op.alter_column(table, "document_id", nullable=False)
    op.create_foreign_key(
        "knowledge_generation_document_fk",
        table,
        "knowledge_canonical_revisions",
        ["canonical_revision_id", "document_id"],
        ["id", "document_id"],
        ondelete="RESTRICT",
    )
    op.create_unique_constraint(
        "knowledge_generation_source_unique", table, ["generation_id", "source_revision_id"]
    )
    op.create_unique_constraint(
        "knowledge_generation_document_unique", table, ["generation_id", "document_id"]
    )
    op.execute("""
        CREATE FUNCTION knowledge_mapping_document() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.document_id IS NULL THEN
                SELECT document_id INTO NEW.document_id FROM knowledge_canonical_revisions
                    WHERE id=NEW.canonical_revision_id;
            END IF;
            RETURN NEW;
        END $$
    """)
    op.execute(
        f"CREATE TRIGGER mapping_document BEFORE INSERT ON {table} "
        "FOR EACH ROW EXECUTE FUNCTION knowledge_mapping_document()"
    )


def downgrade() -> None:
    raise RuntimeError("canonical snapshot retirement is irreversible; restore a database backup")
