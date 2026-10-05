"""Unify workspace identity and persist catalog visibility without changing IDs."""

from alembic import op
import sqlalchemy as sa

revision = "0008_unify_workspace_identity"
down_revision = "0007_create_chat_attachments"
branch_labels = None
depends_on = None

IDENTIFIERS = [
    ("chat_attachments_project_id_fkey", "chat_attachments_workspace_id_fkey"),
    ("projects_kind_check", "workspaces_kind_check"),
    ("projects_pkey", "workspaces_pkey"),
    ("projects_primary_workspace_binding_fk", "workspaces_primary_workspace_binding_fk"),
    ("projects_sort_order_nonnegative", "workspaces_sort_order_nonnegative"),
    ("projects_status_check", "workspaces_status_check"),
    ("projects_system_key_key", "workspaces_system_key_key"),
    ("workspace_bindings_id_project_id_unique", "workspace_bindings_id_workspace_id_unique"),
    (
        "workspace_bindings_one_current_project_unique",
        "workspace_bindings_one_current_workspace_unique",
    ),
    ("workspace_bindings_project_fk", "workspace_bindings_workspace_fk"),
    ("workspace_bindings_project_version_unique", "workspace_bindings_workspace_version_unique"),
    ("workspace_changesets_project_fk", "workspace_changesets_workspace_fk"),
    ("workspace_run_leases_project_fk", "workspace_run_leases_workspace_fk"),
    ("workspace_snapshots_project_fk", "workspace_snapshots_workspace_fk"),
    ("workspace_tasks_binding_project_fk", "workspace_tasks_binding_workspace_fk"),
    ("workspace_tasks_project_fk", "workspace_tasks_workspace_fk"),
    (
        "workspace_tasks_project_thread_binding_unique",
        "workspace_tasks_workspace_thread_binding_unique",
    ),
]


def _rename_identifiers(reverse: bool = False) -> None:
    connection = op.get_bind()
    quote = connection.dialect.identifier_preparer.quote
    for old, new in IDENTIFIERS:
        if reverse:
            old, new = new, old
        rows = (
            connection.execute(
                sa.text(
                    "SELECT c.relname FROM pg_constraint k JOIN pg_class c ON c.oid=k.conrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE k.conname=:name AND n.nspname=current_schema()"
                ),
                {"name": old},
            )
            .scalars()
            .all()
        )
        for table in rows:
            connection.execute(
                sa.text(
                    f"ALTER TABLE {quote(table)} RENAME CONSTRAINT {quote(old)} TO {quote(new)}"
                )
            )
        found = connection.execute(
            sa.text(
                "SELECT 1 FROM pg_indexes WHERE schemaname=current_schema() AND indexname=:name"
            ),
            {"name": old},
        ).scalar()
        if found:
            connection.execute(sa.text(f"ALTER INDEX {quote(old)} RENAME TO {quote(new)}"))


def upgrade() -> None:
    op.rename_table("projects", "workspaces")
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    for table in inspector.get_table_names():
        if any(column["name"] == "project_id" for column in inspector.get_columns(table)):
            op.alter_column(table, "project_id", new_column_name="workspace_id")
    _rename_identifiers()
    op.add_column(
        "workspaces", sa.Column("is_listed", sa.Boolean(), nullable=False, server_default=sa.true())
    )


def downgrade() -> None:
    op.drop_column("workspaces", "is_listed")
    _rename_identifiers(reverse=True)
    inspector = sa.inspect(op.get_bind())
    for table in inspector.get_table_names():
        if any(column["name"] == "workspace_id" for column in inspector.get_columns(table)):
            op.alter_column(table, "workspace_id", new_column_name="project_id")
    op.rename_table("workspaces", "projects")
