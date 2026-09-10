"""Allow a Project to report unavailable while preserving its workspace history.

Revision ID: 0002_project_unavailable
Revises: 0001_projects_workspace_bindings
Create Date: 2026-09-09
"""

from collections.abc import Sequence

from alembic import op


revision: str = "0002_project_unavailable"
down_revision: str | Sequence[str] | None = "0001_projects_workspace_bindings"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("projects_status_check", "projects", type_="check")
    op.create_check_constraint(
        "projects_status_check",
        "projects",
        "status IN ('active', 'unavailable', 'archived')",
    )


def downgrade() -> None:
    op.drop_constraint("projects_status_check", "projects", type_="check")
    op.create_check_constraint(
        "projects_status_check",
        "projects",
        "status IN ('active', 'archived')",
    )
