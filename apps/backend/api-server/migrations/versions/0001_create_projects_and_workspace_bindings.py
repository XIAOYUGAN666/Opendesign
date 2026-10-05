"""Create Phase 1 projects and workspace bindings.

Revision ID: 0001_projects_workspace_bindings
Revises:
Create Date: 2026-09-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_projects_workspace_bindings"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "projects",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("system_key", sa.String(length=100), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("primary_workspace_binding_id", postgresql.UUID(as_uuid=True), nullable=False),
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
        sa.CheckConstraint("kind IN ('managed', 'linked')", name="projects_kind_check"),
        sa.CheckConstraint("status IN ('active', 'archived')", name="projects_status_check"),
        sa.CheckConstraint("sort_order >= 0", name="projects_sort_order_nonnegative"),
        sa.PrimaryKeyConstraint("id", name="projects_pkey"),
        sa.UniqueConstraint("system_key", name="projects_system_key_unique"),
    )
    op.create_table(
        "workspace_bindings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("canonical_root_private", sa.String(), nullable=False),
        sa.Column("canonical_root_key_private", sa.String(), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("binding_version", sa.Integer(), nullable=False),
        sa.Column("sync_policy_version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        sa.Column("last_validated_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint("kind IN ('managed', 'linked')", name="workspace_bindings_kind_check"),
        sa.CheckConstraint(
            "status IN ('active', 'unavailable', 'missing', 'changed', 'revoked')",
            name="workspace_bindings_status_check",
        ),
        sa.CheckConstraint(
            "binding_version > 0", name="workspace_bindings_binding_version_positive"
        ),
        sa.CheckConstraint(
            "sync_policy_version > 0", name="workspace_bindings_sync_policy_version_positive"
        ),
        sa.CheckConstraint(
            "char_length(canonical_root_private) > 0",
            name="workspace_bindings_private_root_present",
        ),
        sa.CheckConstraint(
            "char_length(canonical_root_key_private) > 0",
            name="workspace_bindings_private_root_key_present",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="workspace_bindings_project_fk",
            deferrable=True,
            initially="DEFERRED",
        ),
        sa.PrimaryKeyConstraint("id", name="workspace_bindings_pkey"),
        sa.UniqueConstraint("id", "project_id", name="workspace_bindings_id_project_id_unique"),
        sa.UniqueConstraint(
            "project_id", "binding_version", name="workspace_bindings_project_version_unique"
        ),
    )
    op.create_index(
        "workspace_bindings_one_current_project_unique",
        "workspace_bindings",
        ["project_id"],
        unique=True,
        postgresql_where=sa.text("status <> 'revoked'"),
    )
    op.create_index(
        "workspace_bindings_one_current_root_unique",
        "workspace_bindings",
        ["canonical_root_key_private"],
        unique=True,
        postgresql_where=sa.text("status <> 'revoked'"),
    )
    op.create_foreign_key(
        "projects_primary_workspace_binding_fk",
        "projects",
        "workspace_bindings",
        ["primary_workspace_binding_id", "id"],
        ["id", "project_id"],
        deferrable=True,
        initially="DEFERRED",
    )
    op.create_table(
        "workspace_folder_intents",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("canonical_root_private", sa.String(), nullable=False),
        sa.Column("canonical_root_key_private", sa.String(), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint(
            "expires_at > created_at", name="workspace_folder_intents_expiry_after_creation"
        ),
        sa.CheckConstraint(
            "char_length(canonical_root_private) > 0",
            name="workspace_folder_intents_private_root_present",
        ),
        sa.CheckConstraint(
            "char_length(canonical_root_key_private) > 0",
            name="workspace_folder_intents_private_root_key_present",
        ),
        sa.PrimaryKeyConstraint("id", name="workspace_folder_intents_pkey"),
    )


def downgrade() -> None:
    op.drop_table("workspace_folder_intents")
    op.drop_constraint("projects_primary_workspace_binding_fk", "projects", type_="foreignkey")
    op.drop_index("workspace_bindings_one_current_root_unique", table_name="workspace_bindings")
    op.drop_index("workspace_bindings_one_current_project_unique", table_name="workspace_bindings")
    op.drop_table("workspace_bindings")
    op.drop_table("projects")
