"""Retire obsolete knowledge embedding provider categories.

Revision ID: 70cf4af592b1
Revises: e729ce431ad8
"""

import sqlalchemy as sa
from alembic import op

revision = "70cf4af592b1"
down_revision = "e729ce431ad8"
branch_labels = None
depends_on = None

_CURRENT = (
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
    "visual_embedding_failed",
    "qdrant_unavailable",
    "qdrant_schema_mismatch",
    "qdrant_write_failed",
    "coverage_incomplete",
    "delete_incomplete",
)
_RETIRED = (
    "openai_auth_failed",
    "openai_rate_limited",
    "openai_unavailable",
    "openrouter_auth_failed",
    "openrouter_rate_limited",
    "openrouter_unavailable",
    "openrouter_batch_failed",
)
_TABLES = {
    "knowledge_ingestion_jobs": "coverage_incomplete",
    "knowledge_deletion_jobs": "delete_incomplete",
}


def _replace_constraint(table: str, categories: tuple[str, ...]) -> None:
    name = f"{table}_error_category_check"
    values = ", ".join(f"'{category}'" for category in categories)
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(
        name, table, f"safe_error_category IS NULL OR safe_error_category IN ({values})"
    )


def upgrade() -> None:
    for table, category in _TABLES.items():
        column = sa.column("safe_error_category", sa.String())
        jobs = sa.table(table, column)
        op.execute(jobs.update().where(column.in_(_RETIRED)).values(safe_error_category=category))
        _replace_constraint(table, _CURRENT)


def downgrade() -> None:
    for table in _TABLES:
        _replace_constraint(table, (*_CURRENT, *_RETIRED))
