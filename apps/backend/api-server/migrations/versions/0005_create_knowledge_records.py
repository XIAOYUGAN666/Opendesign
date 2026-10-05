"""Create knowledge catalog, version, ingestion, and deletion records.

Revision ID: 0005_create_knowledge_records
Revises: 0004_allow_pre_snapshot_abort
Create Date: 2026-09-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_create_knowledge_records"
down_revision: str | Sequence[str] | None = "0004_allow_pre_snapshot_abort"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ERROR_CATEGORIES = (
    "unsupported_file_type",
    "file_too_large",
    "file_empty",
    "file_unreadable",
    "file_changed_during_copy",
    "source_exceeds_local_limit",
    "insufficient_storage",
    "duplicate_content",
    "pdf_segment_failed",
    "pdf_single_page_too_large",
    "oversize_requires_pdf",
    "url_invalid",
    "url_not_public",
    "url_redirect_rejected",
    "url_download_too_large",
    "webpage_fetch_failed",
    "webpage_output_incomplete",
    "mineru_auth_failed",
    "mineru_rate_limited",
    "mineru_unavailable",
    "mineru_parse_failed",
    "mineru_output_invalid",
    "mineru_output_unsupported",
    "artifact_integrity_failed",
    "openai_auth_failed",
    "openai_rate_limited",
    "openai_unavailable",
    "openrouter_auth_failed",
    "openrouter_rate_limited",
    "openrouter_unavailable",
    "openrouter_batch_failed",
    "visual_embedding_failed",
    "qdrant_unavailable",
    "qdrant_schema_mismatch",
    "qdrant_write_failed",
    "coverage_incomplete",
    "delete_incomplete",
)
_ERROR_SQL = ", ".join(f"'{value}'" for value in _ERROR_CATEGORIES)


def _timestamps() -> tuple[sa.Column[sa.DateTime], sa.Column[sa.DateTime]]:
    return (
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
    )


def upgrade() -> None:
    op.create_table(
        "knowledge_bases",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=1000), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("state", sa.String(length=20), server_default="active", nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "char_length(name) BETWEEN 1 AND 120", name="knowledge_bases_name_length"
        ),
        sa.CheckConstraint(
            "description IS NULL OR char_length(description) <= 1000",
            name="knowledge_bases_description_length",
        ),
        sa.CheckConstraint("sort_order >= 0", name="knowledge_bases_sort_order_nonnegative"),
        sa.CheckConstraint(
            "state IN ('active', 'deleting', 'delete_failed', 'deleted')",
            name="knowledge_bases_state_check",
        ),
        sa.PrimaryKeyConstraint("id", name="knowledge_bases_pkey"),
    )
    op.create_index(
        "knowledge_bases_sort_created_idx", "knowledge_bases", ["sort_order", "created_at"]
    )

    op.create_table(
        "knowledge_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("knowledge_base_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_kind", sa.String(length=20), nullable=False),
        sa.Column("source_identity_sha256", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("display_url", sa.String(length=2048), nullable=True),
        sa.Column("current_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("state", sa.String(length=20), server_default="processing", nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "source_kind IN ('local_file', 'direct_file_url', 'web_page')",
            name="knowledge_documents_source_kind_check",
        ),
        sa.CheckConstraint(
            "char_length(source_identity_sha256) = 64", name="knowledge_documents_identity_sha256"
        ),
        sa.CheckConstraint(
            "char_length(display_name) BETWEEN 1 AND 255",
            name="knowledge_documents_display_name_length",
        ),
        sa.CheckConstraint(
            "state IN ('processing', 'active', 'failed', 'deleting', 'delete_failed', 'deleted')",
            name="knowledge_documents_state_check",
        ),
        sa.ForeignKeyConstraint(
            ["knowledge_base_id"],
            ["knowledge_bases.id"],
            name="knowledge_documents_base_fk",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="knowledge_documents_pkey"),
        sa.UniqueConstraint("id", "knowledge_base_id", name="knowledge_documents_id_base_unique"),
    )
    op.create_index(
        "knowledge_documents_base_state_idx", "knowledge_documents", ["knowledge_base_id", "state"]
    )
    op.create_index(
        "knowledge_documents_one_live_identity_unique",
        "knowledge_documents",
        ["knowledge_base_id", "source_identity_sha256"],
        unique=True,
        postgresql_where=sa.text("state <> 'deleted'"),
    )

    op.create_table(
        "knowledge_document_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("source_sha256", sa.String(length=64), nullable=False),
        sa.Column("content_fingerprint_sha256", sa.String(length=64), nullable=False),
        sa.Column("source_mime_type", sa.String(length=255), nullable=False),
        sa.Column("source_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("segmented", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("segment_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("mineru_model", sa.String(length=100), nullable=False),
        sa.Column("mineru_output_version", sa.String(length=100), nullable=False),
        sa.Column("artifact_manifest_sha256", sa.String(length=64), nullable=False),
        sa.Column("block_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("chunk_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("point_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("publish_state", sa.String(length=16), server_default="pending", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "version_number > 0", name="knowledge_document_versions_number_positive"
        ),
        sa.CheckConstraint(
            "source_size_bytes >= 0", name="knowledge_document_versions_source_size_nonnegative"
        ),
        sa.CheckConstraint(
            "segment_count >= 0", name="knowledge_document_versions_segment_count_nonnegative"
        ),
        sa.CheckConstraint(
            "block_count >= 0 AND chunk_count >= 0 AND point_count >= 0",
            name="knowledge_document_versions_counts_nonnegative",
        ),
        sa.CheckConstraint(
            "char_length(source_sha256) = 64", name="knowledge_document_versions_source_sha256"
        ),
        sa.CheckConstraint(
            "char_length(content_fingerprint_sha256) = 64",
            name="knowledge_document_versions_content_sha256",
        ),
        sa.CheckConstraint(
            "char_length(artifact_manifest_sha256) = 64",
            name="knowledge_document_versions_manifest_sha256",
        ),
        sa.CheckConstraint(
            "publish_state IN ('pending', 'published', 'superseded', 'failed')",
            name="knowledge_document_versions_publish_state_check",
        ),
        sa.CheckConstraint(
            "publish_state <> 'published' OR published_at IS NOT NULL",
            name="knowledge_document_versions_published_at_required",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["knowledge_documents.id"],
            name="knowledge_document_versions_document_fk",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="knowledge_document_versions_pkey"),
        sa.UniqueConstraint(
            "id", "document_id", name="knowledge_document_versions_id_document_unique"
        ),
        sa.UniqueConstraint(
            "document_id",
            "version_number",
            name="knowledge_document_versions_document_version_unique",
        ),
    )
    op.create_foreign_key(
        "knowledge_documents_current_version_fk",
        "knowledge_documents",
        "knowledge_document_versions",
        ["current_version_id", "id"],
        ["id", "document_id"],
        ondelete="RESTRICT",
        deferrable=True,
        initially="DEFERRED",
    )

    op.create_table(
        "knowledge_ingestion_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("knowledge_base_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_kind", sa.String(length=20), nullable=False),
        sa.Column("idempotency_key", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("stage", sa.String(length=32), server_default="accepted", nullable=False),
        sa.Column("progress", sa.Integer(), server_default="0", nullable=False),
        sa.Column("attempt", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "checkpoint_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("full_source_url_private", sa.Text(), nullable=True),
        sa.Column("source_url_sha256", sa.String(length=64), nullable=True),
        sa.Column(
            "provider_request_ids_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "provider_models_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "expected_counts_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("safe_error_category", sa.String(length=40), nullable=True),
        sa.Column("confirmation_required", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.Column("terminal_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "source_kind IN ('local_file', 'direct_file_url', 'web_page')",
            name="knowledge_ingestion_jobs_source_kind_check",
        ),
        sa.CheckConstraint(
            "progress BETWEEN 0 AND 100", name="knowledge_ingestion_jobs_progress_range"
        ),
        sa.CheckConstraint("attempt > 0", name="knowledge_ingestion_jobs_attempt_positive"),
        sa.CheckConstraint(
            "stage IN ('accepted', 'staged', 'awaiting_confirmation', 'source_prepared', 'mineru_submitted', 'mineru_processing', 'artifacts_saved', 'normalized', 'chunked', 'embedded', 'qdrant_staged', 'coverage_verified', 'published', 'duplicate', 'action_required', 'retryable_failed', 'terminal_failed')",
            name="knowledge_ingestion_jobs_stage_check",
        ),
        sa.CheckConstraint(
            f"safe_error_category IS NULL OR safe_error_category IN ({_ERROR_SQL})",
            name="knowledge_ingestion_jobs_error_category_check",
        ),
        sa.CheckConstraint(
            "source_url_sha256 IS NULL OR char_length(source_url_sha256) = 64",
            name="knowledge_ingestion_jobs_source_url_sha256",
        ),
        sa.CheckConstraint(
            "terminal_at IS NULL OR full_source_url_private IS NULL",
            name="knowledge_ingestion_jobs_terminal_url_cleared",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(checkpoint_json) = 'object' AND "
            "jsonb_typeof(provider_request_ids_json) = 'object' AND "
            "jsonb_typeof(provider_models_json) = 'object' AND "
            "jsonb_typeof(expected_counts_json) = 'object'",
            name="knowledge_ingestion_jobs_json_objects",
        ),
        sa.ForeignKeyConstraint(
            ["knowledge_base_id"],
            ["knowledge_bases.id"],
            name="knowledge_ingestion_jobs_base_fk",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["knowledge_documents.id"],
            name="knowledge_ingestion_jobs_document_fk",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["version_id"],
            ["knowledge_document_versions.id"],
            name="knowledge_ingestion_jobs_version_fk",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="knowledge_ingestion_jobs_pkey"),
        sa.UniqueConstraint(
            "knowledge_base_id",
            "idempotency_key",
            name="knowledge_ingestion_jobs_base_idempotency_unique",
        ),
    )
    op.create_index(
        "knowledge_ingestion_jobs_base_updated_idx",
        "knowledge_ingestion_jobs",
        ["knowledge_base_id", "updated_at"],
    )
    op.create_index(
        "knowledge_ingestion_jobs_one_nonterminal_stage",
        "knowledge_ingestion_jobs",
        ["stage"],
        postgresql_where=sa.text(
            "stage NOT IN ('published', 'duplicate', 'action_required', 'retryable_failed', 'terminal_failed')"
        ),
    )

    op.create_table(
        "knowledge_deletion_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("knowledge_base_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("target_kind", sa.String(length=20), nullable=False),
        sa.Column("state", sa.String(length=20), server_default="deleting", nullable=False),
        sa.Column("attempt", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "target_version_ids_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "artifact_roots_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "checkpoint_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("writes_blocked", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("qdrant_deleted", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("artifacts_deleted", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("metadata_finalized", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("safe_error_category", sa.String(length=40), nullable=True),
        *_timestamps(),
        sa.Column("terminal_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "target_kind IN ('knowledge_base', 'document')",
            name="knowledge_deletion_jobs_target_kind_check",
        ),
        sa.CheckConstraint(
            "state IN ('deleting', 'delete_failed', 'deleted')",
            name="knowledge_deletion_jobs_state_check",
        ),
        sa.CheckConstraint("attempt > 0", name="knowledge_deletion_jobs_attempt_positive"),
        sa.CheckConstraint(
            "(target_kind = 'knowledge_base' AND document_id IS NULL) OR (target_kind = 'document' AND document_id IS NOT NULL)",
            name="knowledge_deletion_jobs_target_shape",
        ),
        sa.CheckConstraint(
            f"safe_error_category IS NULL OR safe_error_category IN ({_ERROR_SQL})",
            name="knowledge_deletion_jobs_error_category_check",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(target_version_ids_json) = 'array' AND "
            "jsonb_typeof(artifact_roots_json) = 'array' AND "
            "jsonb_typeof(checkpoint_json) = 'object'",
            name="knowledge_deletion_jobs_json_shapes",
        ),
        sa.ForeignKeyConstraint(
            ["knowledge_base_id"],
            ["knowledge_bases.id"],
            name="knowledge_deletion_jobs_base_fk",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["knowledge_documents.id"],
            name="knowledge_deletion_jobs_document_fk",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="knowledge_deletion_jobs_pkey"),
    )
    op.create_index(
        "knowledge_deletion_jobs_state_idx",
        "knowledge_deletion_jobs",
        ["state"],
        postgresql_where=sa.text("state <> 'deleted'"),
    )
    op.create_index(
        "knowledge_deletion_jobs_one_nonterminal_base_unique",
        "knowledge_deletion_jobs",
        ["knowledge_base_id"],
        unique=True,
        postgresql_where=sa.text("target_kind = 'knowledge_base' AND state <> 'deleted'"),
    )
    op.create_index(
        "knowledge_deletion_jobs_one_nonterminal_document_unique",
        "knowledge_deletion_jobs",
        ["knowledge_base_id", "document_id"],
        unique=True,
        postgresql_where=sa.text("target_kind = 'document' AND state <> 'deleted'"),
    )


def downgrade() -> None:
    op.drop_table("knowledge_deletion_jobs")
    op.drop_table("knowledge_ingestion_jobs")
    op.drop_constraint(
        "knowledge_documents_current_version_fk", "knowledge_documents", type_="foreignkey"
    )
    op.drop_table("knowledge_document_versions")
    op.drop_table("knowledge_documents")
    op.drop_table("knowledge_bases")
