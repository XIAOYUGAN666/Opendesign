"""Index document and journal ownership for incremental erasure."""

from alembic import op

revision = "6d10b7fe2063"
down_revision = "5a19d8bcf06e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "knowledge_generation_by_document",
        "knowledge_generation_canonical_revisions",
        ["document_id", "generation_id"],
    )
    op.create_index(
        "knowledge_ingestion_checkpoint_scope",
        "knowledge_ingestion_jobs",
        ["checkpoint_json"],
        postgresql_using="gin",
        postgresql_ops={"checkpoint_json": "jsonb_path_ops"},
    )
    op.create_index(
        "knowledge_mutation_result_scope",
        "knowledge_mutations",
        ["result_json"],
        postgresql_using="gin",
        postgresql_ops={"result_json": "jsonb_path_ops"},
    )


def downgrade() -> None:
    op.drop_index("knowledge_mutation_result_scope", table_name="knowledge_mutations")
    op.drop_index("knowledge_ingestion_checkpoint_scope", table_name="knowledge_ingestion_jobs")
    op.drop_index(
        "knowledge_generation_by_document", table_name="knowledge_generation_canonical_revisions"
    )
