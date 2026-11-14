"""Allow a durable error category for unexpected ingestion interruptions."""

import sqlalchemy as sa
from alembic import op

revision = "f4c2a8d906e1"
down_revision = "6d10b7fe2063"
branch_labels = None
depends_on = None

_PREVIOUS = (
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
_TABLES = {
    "knowledge_ingestion_jobs": "coverage_incomplete",
    "knowledge_deletion_jobs": "delete_incomplete",
}


def _replace_constraints(categories: tuple[str, ...]) -> None:
    values = ", ".join(f"'{category}'" for category in categories)
    for table in _TABLES:
        name = f"{table}_error_category_check"
        op.drop_constraint(name, table, type_="check")
        op.create_check_constraint(
            name, table, f"safe_error_category IS NULL OR safe_error_category IN ({values})"
        )


def upgrade() -> None:
    _replace_constraints((*_PREVIOUS, "ingestion_interrupted"))


def downgrade() -> None:
    column = sa.column("safe_error_category", sa.String())
    for table, replacement in _TABLES.items():
        jobs = sa.table(table, column)
        op.execute(
            jobs.update()
            .where(column == "ingestion_interrupted")
            .values(safe_error_category=replacement)
        )
    _replace_constraints(_PREVIOUS)
