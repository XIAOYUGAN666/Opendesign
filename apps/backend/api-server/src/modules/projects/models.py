from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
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
from src.modules.projects.enums import (
    ProjectKind,
    ProjectStatus,
    WorkspaceApplyJournalState,
    WorkspaceApplyJournalStepState,
    WorkspaceBindingStatus,
    WorkspaceChangeKind,
    WorkspaceChangeSetState,
    WorkspaceRunLeaseState,
    WorkspaceSnapshotState,
)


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
            "workspace_revision > 0", name="workspace_bindings_workspace_revision_positive"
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
    workspace_revision: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="1")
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


class WorkspaceSnapshot(Base):
    __tablename__ = "workspace_snapshots"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="workspace_snapshots_project_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_binding_id"],
            ["workspace_bindings.id"],
            name="workspace_snapshots_binding_fk",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "workspace_binding_version > 0", name="workspace_snapshots_binding_version_positive"
        ),
        CheckConstraint(
            "workspace_revision > 0", name="workspace_snapshots_workspace_revision_positive"
        ),
        CheckConstraint(
            "sync_policy_version > 0", name="workspace_snapshots_sync_policy_version_positive"
        ),
        CheckConstraint(
            "state IN ('capturing', 'committed', 'invalidated')",
            name="workspace_snapshots_state_check",
        ),
        CheckConstraint(
            "char_length(manifest_digest) = 64", name="workspace_snapshots_manifest_digest_sha256"
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    project_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    workspace_binding_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    workspace_binding_version: Mapped[int] = mapped_column(Integer, nullable=False)
    workspace_revision: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sync_policy_version: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[WorkspaceSnapshotState] = mapped_column(String(16), nullable=False)
    manifest_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    committed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class WorkspaceSnapshotEntry(Base):
    __tablename__ = "workspace_snapshot_entries"
    __table_args__ = (
        ForeignKeyConstraint(
            ["snapshot_id"],
            ["workspace_snapshots.id"],
            name="workspace_snapshot_entries_snapshot_fk",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "snapshot_id", "ordinal", name="workspace_snapshot_entries_ordinal_unique"
        ),
        UniqueConstraint(
            "snapshot_id", "relative_path", name="workspace_snapshot_entries_path_unique"
        ),
        UniqueConstraint(
            "snapshot_id",
            "casefolded_path_key",
            name="workspace_snapshot_entries_casefolded_path_unique",
        ),
        CheckConstraint("ordinal >= 0", name="workspace_snapshot_entries_ordinal_nonnegative"),
        CheckConstraint("size_bytes >= 0", name="workspace_snapshot_entries_size_nonnegative"),
        CheckConstraint("char_length(sha256) = 64", name="workspace_snapshot_entries_sha256"),
        CheckConstraint(
            "char_length(relative_path) <= 1024", name="workspace_snapshot_entries_path_length"
        ),
        CheckConstraint(
            "char_length(casefolded_path_key) <= 1024",
            name="workspace_snapshot_entries_casefolded_path_length",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    snapshot_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    relative_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    casefolded_path_key: Mapped[str] = mapped_column(String(1024), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    blob_key: Mapped[str | None] = mapped_column(String(512), nullable=True)


class WorkspaceRunLease(Base):
    __tablename__ = "workspace_run_leases"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="workspace_run_leases_project_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_binding_id"],
            ["workspace_bindings.id"],
            name="workspace_run_leases_binding_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["snapshot_id"],
            ["workspace_snapshots.id"],
            name="workspace_run_leases_snapshot_fk",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "project_id",
            "thread_id",
            "run_id",
            "workspace_binding_version",
            name="workspace_run_leases_idempotency_unique",
        ),
        CheckConstraint(
            "workspace_binding_version > 0", name="workspace_run_leases_binding_version_positive"
        ),
        CheckConstraint(
            "state IN ('preparing', 'active', 'staging', 'applying', 'completed', "
            "'interrupted', 'aborted', 'recovery_required')",
            name="workspace_run_leases_state_check",
        ),
        CheckConstraint(
            "snapshot_id IS NOT NULL OR state IN ('preparing', 'aborted')",
            name="workspace_run_leases_snapshot_required_after_preparing",
        ),
        CheckConstraint(
            "sandbox_generation IS NULL OR sandbox_generation > 0",
            name="workspace_run_leases_generation_positive",
        ),
        Index(
            "workspace_run_leases_one_nonterminal_project_unique",
            "project_id",
            unique=True,
            postgresql_where=text("state NOT IN ('completed', 'aborted')"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    project_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    workspace_binding_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    workspace_binding_version: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True), nullable=True)
    thread_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    sandbox_generation: Mapped[int | None] = mapped_column(Integer, nullable=True)
    state: Mapped[WorkspaceRunLeaseState] = mapped_column(String(20), nullable=False)
    heartbeat_deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class WorkspaceChangeSet(Base):
    __tablename__ = "workspace_changesets"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="workspace_changesets_project_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_binding_id"],
            ["workspace_bindings.id"],
            name="workspace_changesets_binding_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["lease_id"],
            ["workspace_run_leases.id"],
            name="workspace_changesets_lease_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["snapshot_id"],
            ["workspace_snapshots.id"],
            name="workspace_changesets_snapshot_fk",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "workspace_binding_version > 0", name="workspace_changesets_binding_version_positive"
        ),
        CheckConstraint("sandbox_generation > 0", name="workspace_changesets_generation_positive"),
        CheckConstraint(
            "state IN ('staging', 'ready', 'applying', 'applied', 'conflicted', "
            "'abandoned', 'expired', 'recovery_required')",
            name="workspace_changesets_state_check",
        ),
        CheckConstraint(
            "state NOT IN ('ready', 'conflicted') OR expires_at IS NOT NULL",
            name="workspace_changesets_retention_required",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    project_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    workspace_binding_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    workspace_binding_version: Mapped[int] = mapped_column(Integer, nullable=False)
    lease_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    snapshot_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    sandbox_generation: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[WorkspaceChangeSetState] = mapped_column(String(20), nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class WorkspaceChange(Base):
    __tablename__ = "workspace_changes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["changeset_id"],
            ["workspace_changesets.id"],
            name="workspace_changes_changeset_fk",
            ondelete="CASCADE",
        ),
        UniqueConstraint("changeset_id", "ordinal", name="workspace_changes_ordinal_unique"),
        UniqueConstraint(
            "changeset_id", "client_operation_id", name="workspace_changes_client_operation_unique"
        ),
        UniqueConstraint("changeset_id", "relative_path", name="workspace_changes_path_unique"),
        UniqueConstraint(
            "changeset_id", "casefolded_path_key", name="workspace_changes_casefolded_path_unique"
        ),
        CheckConstraint("ordinal >= 0", name="workspace_changes_ordinal_nonnegative"),
        CheckConstraint("kind IN ('add', 'modify', 'delete')", name="workspace_changes_kind_check"),
        CheckConstraint("char_length(relative_path) <= 1024", name="workspace_changes_path_length"),
        CheckConstraint(
            "char_length(casefolded_path_key) <= 1024",
            name="workspace_changes_casefolded_path_length",
        ),
        CheckConstraint(
            "(kind = 'add' AND baseline_sha256 IS NULL) OR "
            "(kind IN ('modify', 'delete') AND baseline_sha256 IS NOT NULL)",
            name="workspace_changes_baseline_by_kind",
        ),
        CheckConstraint(
            "(kind = 'delete' AND result_sha256 IS NULL AND result_size_bytes IS NULL "
            "AND result_blob_key IS NULL) OR "
            "(kind IN ('add', 'modify') AND result_sha256 IS NOT NULL "
            "AND result_size_bytes IS NOT NULL AND result_size_bytes >= 0)",
            name="workspace_changes_result_by_kind",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    changeset_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    client_operation_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    kind: Mapped[WorkspaceChangeKind] = mapped_column(String(16), nullable=False)
    relative_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    casefolded_path_key: Mapped[str] = mapped_column(String(1024), nullable=False)
    baseline_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    result_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    result_size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    result_blob_key: Mapped[str | None] = mapped_column(String(512), nullable=True)


class WorkspaceApplyJournal(Base):
    __tablename__ = "workspace_apply_journals"
    __table_args__ = (
        ForeignKeyConstraint(
            ["changeset_id"],
            ["workspace_changesets.id"],
            name="workspace_apply_journals_changeset_fk",
            ondelete="CASCADE",
        ),
        UniqueConstraint("changeset_id", name="workspace_apply_journals_changeset_unique"),
        CheckConstraint(
            "state IN ('preparing', 'applying', 'committed', 'rolling_back', 'recovered', "
            "'recovery_required')",
            name="workspace_apply_journals_state_check",
        ),
        CheckConstraint(
            "state <> 'committed' OR committed_at IS NOT NULL",
            name="workspace_apply_journals_committed_at_required",
        ),
        CheckConstraint(
            "state <> 'recovered' OR recovered_at IS NOT NULL",
            name="workspace_apply_journals_recovered_at_required",
        ),
        CheckConstraint(
            "state <> 'recovery_required' OR recovery_reason IS NOT NULL",
            name="workspace_apply_journals_recovery_reason_required",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    changeset_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    state: Mapped[WorkspaceApplyJournalState] = mapped_column(String(20), nullable=False)
    committed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    recovered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    recovery_reason: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class WorkspaceApplyJournalStep(Base):
    __tablename__ = "workspace_apply_journal_steps"
    __table_args__ = (
        ForeignKeyConstraint(
            ["journal_id"],
            ["workspace_apply_journals.id"],
            name="workspace_apply_journal_steps_journal_fk",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["change_id"],
            ["workspace_changes.id"],
            name="workspace_apply_journal_steps_change_fk",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "journal_id", "ordinal", name="workspace_apply_journal_steps_ordinal_unique"
        ),
        UniqueConstraint(
            "journal_id", "change_id", name="workspace_apply_journal_steps_change_unique"
        ),
        CheckConstraint("ordinal >= 0", name="workspace_apply_journal_steps_ordinal_nonnegative"),
        CheckConstraint(
            "state IN ('prepared', 'applied', 'rolled_back')",
            name="workspace_apply_journal_steps_state_check",
        ),
        CheckConstraint(
            "state <> 'prepared' OR completed_at IS NULL",
            name="workspace_apply_journal_steps_prepared_has_no_completion",
        ),
        CheckConstraint(
            "state = 'prepared' OR completed_at IS NOT NULL",
            name="workspace_apply_journal_steps_terminal_completion_required",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    journal_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    change_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[WorkspaceApplyJournalStepState] = mapped_column(String(16), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
