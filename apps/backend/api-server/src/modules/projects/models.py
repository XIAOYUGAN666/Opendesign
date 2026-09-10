from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PostgresUUID
from sqlalchemy.orm import Mapped, mapped_column

from src.infrastructure.database.base import Base
from src.modules.projects.enums import ProjectKind, ProjectStatus, WorkspaceBindingStatus


class Project(Base):
    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint("kind IN ('managed', 'linked')", name="projects_kind_check"),
        CheckConstraint(
            "status IN ('active', 'unavailable', 'archived')",
            name="projects_status_check",
        ),
        CheckConstraint("sort_order >= 0", name="projects_sort_order_nonnegative"),
        ForeignKeyConstraint(
            ["primary_workspace_binding_id", "id"],
            ["workspace_bindings.id", "workspace_bindings.project_id"],
            name="projects_primary_workspace_binding_fk",
            deferrable=True,
            initially="DEFERRED",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    system_key: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    kind: Mapped[ProjectKind] = mapped_column(String(16), nullable=False)
    status: Mapped[ProjectStatus] = mapped_column(
        String(16), nullable=False, server_default="active"
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    primary_workspace_binding_id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class WorkspaceBinding(Base):
    __tablename__ = "workspace_bindings"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="workspace_bindings_project_fk",
            deferrable=True,
            initially="DEFERRED",
        ),
        UniqueConstraint("id", "project_id", name="workspace_bindings_id_project_id_unique"),
        UniqueConstraint(
            "project_id", "binding_version", name="workspace_bindings_project_version_unique"
        ),
        CheckConstraint("kind IN ('managed', 'linked')", name="workspace_bindings_kind_check"),
        CheckConstraint(
            "status IN ('active', 'unavailable', 'missing', 'changed', 'revoked')",
            name="workspace_bindings_status_check",
        ),
        CheckConstraint("binding_version > 0", name="workspace_bindings_binding_version_positive"),
        CheckConstraint(
            "sync_policy_version > 0", name="workspace_bindings_sync_policy_version_positive"
        ),
        CheckConstraint(
            "char_length(canonical_root_private) > 0",
            name="workspace_bindings_private_root_present",
        ),
        CheckConstraint(
            "char_length(canonical_root_key_private) > 0",
            name="workspace_bindings_private_root_key_present",
        ),
        Index(
            "workspace_bindings_one_current_project_unique",
            "project_id",
            unique=True,
            postgresql_where=text("status <> 'revoked'"),
        ),
        Index(
            "workspace_bindings_one_current_root_unique",
            "canonical_root_key_private",
            unique=True,
            postgresql_where=text("status <> 'revoked'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    project_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    kind: Mapped[ProjectKind] = mapped_column(String(16), nullable=False)
    canonical_root_private: Mapped[str] = mapped_column(String, nullable=False)
    canonical_root_key_private: Mapped[str] = mapped_column(String, nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    binding_version: Mapped[int] = mapped_column(Integer, nullable=False)
    sync_policy_version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    status: Mapped[WorkspaceBindingStatus] = mapped_column(
        String(16), nullable=False, server_default="active"
    )
    last_validated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class WorkspaceFolderIntent(Base):
    __tablename__ = "workspace_folder_intents"
    __table_args__ = (
        CheckConstraint(
            "expires_at > created_at", name="workspace_folder_intents_expiry_after_creation"
        ),
        CheckConstraint(
            "char_length(canonical_root_private) > 0",
            name="workspace_folder_intents_private_root_present",
        ),
        CheckConstraint(
            "char_length(canonical_root_key_private) > 0",
            name="workspace_folder_intents_private_root_key_present",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    canonical_root_private: Mapped[str] = mapped_column(String, nullable=False)
    canonical_root_key_private: Mapped[str] = mapped_column(String, nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
