"""Persist immutable chat attachments, claims and document extraction jobs."""

from alembic import op
import sqlalchemy as sa

revision = "0007_create_chat_attachments"
down_revision = "0005_create_knowledge_records"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "chat_attachments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("principal", sa.String(64), nullable=False),
        sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("workspace_binding_version", sa.Integer(), nullable=False),
        sa.Column("thread_id", sa.Uuid(), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("mime_type", sa.String(127), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(64)),
        sa.Column("object_key", sa.String(120)),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.CheckConstraint("size_bytes >= 0", name="chat_attachments_size_nonnegative"),
        sa.CheckConstraint(
            "workspace_binding_version > 0", name="chat_attachments_binding_positive"
        ),
        sa.CheckConstraint(
            "status IN ('uploading','ready','sealed','referenced','failed','cancelled')",
            name="chat_attachments_status",
        ),
    )
    op.create_index("ix_chat_attachments_thread_id", "chat_attachments", ["thread_id"])
    op.create_table(
        "chat_attachment_references",
        sa.Column("thread_id", sa.Uuid(), primary_key=True),
        sa.Column("message_id", sa.String(255), primary_key=True),
        sa.Column(
            "attachment_id", sa.Uuid(), sa.ForeignKey("chat_attachments.id"), primary_key=True
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_table(
        "chat_attachment_extractions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("attachment_id", sa.Uuid(), sa.ForeignKey("chat_attachments.id"), nullable=False),
        sa.Column("source_sha256", sa.String(64), nullable=False),
        sa.Column("converter_version", sa.String(64), nullable=False),
        sa.Column("profile", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("object_key", sa.String(120)),
        sa.Column("sha256", sa.String(64)),
        sa.Column("size_bytes", sa.BigInteger()),
        sa.Column("error_category", sa.String(64)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint(
            "attachment_id",
            "source_sha256",
            "converter_version",
            "profile",
            name="chat_attachment_extraction_cache_key",
        ),
        sa.CheckConstraint(
            "status IN ('pending','running','ready','empty','failed','unsupported')",
            name="chat_attachment_extractions_status",
        ),
    )


def downgrade() -> None:
    op.drop_table("chat_attachment_extractions")
    op.drop_table("chat_attachment_references")
    op.drop_table("chat_attachments")
