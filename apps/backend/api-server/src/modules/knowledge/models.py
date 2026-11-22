from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    FetchedValue,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    event,
    func,
    inspect,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgresUUID
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Mapped, Mapper, mapped_column, validates

from src.infrastructure.database.base import Base
from src.modules.knowledge.enums import (
    DeletionState,
    DeletionTargetKind,
    DocumentState,
    IngestionStage,
    KnowledgeBaseState,
    KnowledgeErrorCategory,
    SourceKind,
)
from src.modules.knowledge.ingestion.chunking.registry import ChunkTemplateName
from src.modules.knowledge.schemas import PROCESSING_LOG_LIMIT, KnowledgeProcessingLog

_KNOWLEDGE_ERROR_SQL = ", ".join(f"'{item.value}'" for item in KnowledgeErrorCategory)


class KnowledgeBase(Base):
    __tablename__ = "knowledge_bases"
    __table_args__ = (
        CheckConstraint("char_length(name) BETWEEN 1 AND 120", name="knowledge_bases_name_length"),
        CheckConstraint(
            "description IS NULL OR char_length(description) <= 1000",
            name="knowledge_bases_description_length",
        ),
        CheckConstraint("sort_order >= 0", name="knowledge_bases_sort_order_nonnegative"),
        CheckConstraint(
            "state IN ('active', 'deleting', 'delete_failed', 'deleted')",
            name="knowledge_bases_state_check",
        ),
        Index("knowledge_bases_sort_created_idx", "sort_order", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    chunk_template: Mapped[ChunkTemplateName] = mapped_column(
        String(32), nullable=False, server_default="general"
    )
    enrichment_plan: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )
    compilation_plan: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )
    index_profile: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    state: Mapped[KnowledgeBaseState] = mapped_column(
        String(20), nullable=False, server_default="active"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"
    __table_args__ = (
        CheckConstraint(
            "source_kind IN ('local_file', 'direct_file_url', 'web_page')",
            name="knowledge_documents_source_kind_check",
        ),
        CheckConstraint(
            "char_length(source_identity_sha256) = 64", name="knowledge_documents_identity_sha256"
        ),
        CheckConstraint(
            "char_length(display_name) BETWEEN 1 AND 255",
            name="knowledge_documents_display_name_length",
        ),
        CheckConstraint(
            "state IN ('processing', 'active', 'failed', 'deleting', 'delete_failed', 'deleted')",
            name="knowledge_documents_state_check",
        ),
        UniqueConstraint("id", "knowledge_base_id", name="knowledge_documents_id_base_unique"),
        ForeignKeyConstraint(
            ["knowledge_base_id"],
            ["knowledge_bases.id"],
            name="knowledge_documents_base_fk",
            ondelete="RESTRICT",
        ),
        Index("knowledge_documents_base_state_idx", "knowledge_base_id", "state"),
        Index(
            "knowledge_documents_one_live_identity_unique",
            "knowledge_base_id",
            "source_identity_sha256",
            unique=True,
            postgresql_where=text("state <> 'deleted'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    knowledge_base_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    source_kind: Mapped[SourceKind] = mapped_column(String(20), nullable=False)
    source_identity_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    display_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    chunk_template: Mapped[ChunkTemplateName | None] = mapped_column(String(32))
    manual_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )
    metadata_revision: Mapped[int] = mapped_column(Integer, server_default="0")
    withdrawn_revision_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True))
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    revision: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    state: Mapped[DocumentState] = mapped_column(
        String(20), nullable=False, server_default="processing"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class KnowledgeIngestionJob(Base):
    __tablename__ = "knowledge_ingestion_jobs"
    __table_args__ = (
        Index(
            "knowledge_ingestion_checkpoint_scope",
            "checkpoint_json",
            postgresql_using="gin",
            postgresql_ops={"checkpoint_json": "jsonb_path_ops"},
        ),
        CheckConstraint(
            "source_kind IN ('local_file', 'direct_file_url', 'web_page')",
            name="knowledge_ingestion_jobs_source_kind_check",
        ),
        CheckConstraint(
            "progress BETWEEN 0 AND 100", name="knowledge_ingestion_jobs_progress_range"
        ),
        CheckConstraint("attempt > 0", name="knowledge_ingestion_jobs_attempt_positive"),
        CheckConstraint(
            "stage IN ('accepted', 'staged', 'cancel_requested', 'canceled', 'source_prepared', 'mineru_submitted', 'mineru_processing', 'artifacts_saved', 'normalized', 'chunked', 'embedded', 'qdrant_staged', 'coverage_verified', 'published', 'duplicate', 'action_required', 'retryable_failed', 'terminal_failed', 'canceled')",
            name="knowledge_ingestion_jobs_stage_check",
        ),
        CheckConstraint(
            f"safe_error_category IS NULL OR safe_error_category IN ({_KNOWLEDGE_ERROR_SQL})",
            name="knowledge_ingestion_jobs_error_category_check",
        ),
        CheckConstraint(
            "source_url_sha256 IS NULL OR char_length(source_url_sha256) = 64",
            name="knowledge_ingestion_jobs_source_url_sha256",
        ),
        CheckConstraint(
            "jsonb_typeof(checkpoint_json) = 'object' AND "
            "jsonb_typeof(provider_request_ids_json) = 'object' AND "
            "jsonb_typeof(provider_models_json) = 'object' AND "
            "jsonb_typeof(expected_counts_json) = 'object'",
            name="knowledge_ingestion_jobs_json_objects",
        ),
        ForeignKeyConstraint(
            ["knowledge_base_id"],
            ["knowledge_bases.id"],
            name="knowledge_ingestion_jobs_base_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["document_id", "knowledge_base_id"],
            ["knowledge_documents.id", "knowledge_documents.knowledge_base_id"],
            name="knowledge_ingestion_jobs_document_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["source_revision_id", "document_id"],
            ["knowledge_source_revisions.id", "knowledge_source_revisions.document_id"],
            name="knowledge_ingestion_jobs_source_fk",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "knowledge_base_id",
            "idempotency_key",
            name="knowledge_ingestion_jobs_base_idempotency_unique",
        ),
        Index("knowledge_ingestion_jobs_base_updated_idx", "knowledge_base_id", "updated_at"),
        Index(
            "knowledge_ingestion_jobs_one_nonterminal_stage",
            "stage",
            postgresql_where=text(
                "stage NOT IN ('published', 'duplicate', 'action_required', 'retryable_failed', 'terminal_failed', 'canceled')"
            ),
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    knowledge_base_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    document_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True), nullable=True)
    source_revision_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True))
    candidate_canonical_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True))
    terminal_version_receipt_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True))
    source_kind: Mapped[SourceKind] = mapped_column(String(20), nullable=False)
    idempotency_key: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    stage: Mapped[IngestionStage] = mapped_column(
        String(32), nullable=False, server_default="accepted"
    )
    progress: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    generation: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True), nullable=False, server_default=func.gen_random_uuid()
    )
    cancel_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checkpoint_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    chunking_plan: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    enrichment_plan: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    compilation_plan: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    source_url_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    provider_request_ids_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    provider_models_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    expected_counts_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    safe_error_category: Mapped[KnowledgeErrorCategory | None] = mapped_column(
        String(40), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    terminal_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


@event.listens_for(KnowledgeIngestionJob, "before_insert")
@event.listens_for(KnowledgeIngestionJob, "before_update")
def _record_processing_transition(
    _mapper: Mapper[KnowledgeIngestionJob],
    _connection: Connection,
    job: KnowledgeIngestionJob,
) -> None:
    # Mapper hooks change only this row's local JSON column, in the same flush.
    # Checkpoint writes without a lifecycle change must not fabricate log events.
    state = inspect(job)
    if state.persistent and not any(
        state.attrs[name].history.has_changes()
        for name in ("stage", "attempt", "safe_error_category")
    ):
        return
    checkpoint = dict(job.checkpoint_json or {})
    history = [
        KnowledgeProcessingLog.model_validate(item)
        for item in checkpoint.get("processing_logs", [])
    ]
    observation = KnowledgeProcessingLog(
        time=datetime.now(UTC),
        stage=job.stage or IngestionStage.ACCEPTED,
        attempt=job.attempt or 1,
        error_category=job.safe_error_category,
    )
    job.checkpoint_json = {
        **checkpoint,
        "processing_logs": [
            item.model_dump(mode="json")
            for item in (*history[-(PROCESSING_LOG_LIMIT - 1) :], observation)
        ],
    }


class KnowledgeDeletionJob(Base):
    __tablename__ = "knowledge_deletion_jobs"
    __table_args__ = (
        CheckConstraint(
            "target_kind IN ('knowledge_base', 'document')",
            name="knowledge_deletion_jobs_target_kind_check",
        ),
        CheckConstraint(
            "state IN ('deleting', 'delete_failed', 'deleted')",
            name="knowledge_deletion_jobs_state_check",
        ),
        CheckConstraint("attempt > 0", name="knowledge_deletion_jobs_attempt_positive"),
        CheckConstraint(
            "(target_kind = 'knowledge_base' AND document_id IS NULL) OR (target_kind = 'document' AND document_id IS NOT NULL)",
            name="knowledge_deletion_jobs_target_shape",
        ),
        CheckConstraint(
            f"safe_error_category IS NULL OR safe_error_category IN ({_KNOWLEDGE_ERROR_SQL})",
            name="knowledge_deletion_jobs_error_category_check",
        ),
        CheckConstraint(
            "jsonb_typeof(target_version_ids_json) = 'array' AND "
            "jsonb_typeof(artifact_roots_json) = 'array' AND "
            "jsonb_typeof(checkpoint_json) = 'object'",
            name="knowledge_deletion_jobs_json_shapes",
        ),
        ForeignKeyConstraint(
            ["knowledge_base_id"],
            ["knowledge_bases.id"],
            name="knowledge_deletion_jobs_base_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["document_id"],
            ["knowledge_documents.id"],
            name="knowledge_deletion_jobs_document_fk",
            ondelete="RESTRICT",
        ),
        Index(
            "knowledge_deletion_jobs_state_idx",
            "state",
            postgresql_where=text("state <> 'deleted'"),
        ),
        Index(
            "knowledge_deletion_jobs_one_nonterminal_base_unique",
            "knowledge_base_id",
            unique=True,
            postgresql_where=text("target_kind = 'knowledge_base' AND state <> 'deleted'"),
        ),
        Index(
            "knowledge_deletion_jobs_one_nonterminal_document_unique",
            "knowledge_base_id",
            "document_id",
            unique=True,
            postgresql_where=text("target_kind = 'document' AND state <> 'deleted'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    knowledge_base_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    document_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True), nullable=True)
    target_kind: Mapped[DeletionTargetKind] = mapped_column(String(20), nullable=False)
    state: Mapped[DeletionState] = mapped_column(
        String(20), nullable=False, server_default="deleting"
    )
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    target_version_ids_json: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    artifact_roots_json: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    checkpoint_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    writes_blocked: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    qdrant_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    artifacts_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    metadata_finalized: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    safe_error_category: Mapped[KnowledgeErrorCategory | None] = mapped_column(
        String(40), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    terminal_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class KnowledgeMutation(Base):
    """Durable command identity and per-target outcome; never UI-owned state."""

    __tablename__ = "knowledge_mutations"
    __table_args__ = (
        Index(
            "knowledge_mutation_result_scope",
            "result_json",
            postgresql_using="gin",
            postgresql_ops={"result_json": "jsonb_path_ops"},
        ),
        ForeignKeyConstraint(["knowledge_base_id"], ["knowledge_bases.id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(
            ["document_id", "knowledge_base_id"],
            ["knowledge_documents.id", "knowledge_documents.knowledge_base_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["expected_canonical_id", "document_id"],
            ["knowledge_canonical_revisions.id", "knowledge_canonical_revisions.document_id"],
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "knowledge_base_id",
            "idempotency_key",
            name="knowledge_mutations_base_idempotency_unique",
        ),
        CheckConstraint(
            "state IN ('queued','running','applied','partial','failed','conflict')",
            name="knowledge_mutations_state_check",
        ),
        CheckConstraint(
            "char_length(command_sha256) = 64", name="knowledge_mutations_command_sha256"
        ),
        Index("knowledge_mutations_state_created_idx", "state", "created_at"),
    )
    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    knowledge_base_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    document_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    idempotency_key: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    command_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    command_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    expected_revisions_json: Mapped[dict[str, int]] = mapped_column(JSONB, nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False, server_default="queued")
    expected_canonical_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True))
    candidate_canonical_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True))
    terminal_version_receipt_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True))
    result_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error_category: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class SourceRevision(Base):
    __tablename__ = "knowledge_source_revisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "knowledge_base_id"],
            ["knowledge_documents.id", "knowledge_documents.knowledge_base_id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "char_length(sha256) = 64 AND size_bytes > 0",
            name="knowledge_source_revision_measurement",
        ),
        UniqueConstraint("id", "document_id", name="knowledge_source_document_unique"),
        UniqueConstraint("document_id", "sha256", name="knowledge_source_bytes_unique"),
        CheckConstraint(
            "source_kind IN ('local_file','direct_file_url','web_page')",
            name="knowledge_source_kind_check",
        ),
    )
    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    knowledge_base_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    document_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    artifact_ref: Mapped[str] = mapped_column(Text, nullable=False)
    source_mime_type: Mapped[str] = mapped_column(
        String(255), nullable=False, server_default="application/octet-stream"
    )
    source_kind: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default="local_file"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CanonicalRevision(Base):
    __tablename__ = "knowledge_canonical_revisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_revision_id"], ["knowledge_source_revisions.id"], ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["source_revision_id", "document_id"],
            ["knowledge_source_revisions.id", "knowledge_source_revisions.document_id"],
            name="knowledge_canonical_source_document_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["parent_canonical_revision_id", "document_id"],
            ["knowledge_canonical_revisions.id", "knowledge_canonical_revisions.document_id"],
            name="knowledge_canonical_parent_document_fk",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "char_length(manifest_sha256) = 64", name="knowledge_canonical_manifest_sha"
        ),
        UniqueConstraint("id", "source_revision_id", name="knowledge_canonical_source_unique"),
        UniqueConstraint("id", "document_id", name="knowledge_canonical_document_unique"),
        UniqueConstraint(
            "document_id", "revision_number", name="knowledge_canonical_ordinal_unique"
        ),
        CheckConstraint("revision_number > 0", name="knowledge_canonical_ordinal_positive"),
        CheckConstraint(
            "parent_canonical_revision_id IS NULL OR parent_canonical_revision_id <> id",
            name="knowledge_canonical_no_self_parent",
        ),
    )
    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    source_revision_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    document_id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True), nullable=False, server_default=FetchedValue()
    )
    revision_number: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=FetchedValue()
    )
    parent_canonical_revision_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True))
    mutation_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True))
    parser_version: Mapped[str] = mapped_column(String(255), nullable=False)
    normalizer_version: Mapped[str] = mapped_column(String(255), nullable=False)
    manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CanonicalBrowseProjection(Base):
    __tablename__ = "knowledge_canonical_browse"

    canonical_revision_id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True),
        ForeignKey("knowledge_canonical_revisions.id", ondelete="CASCADE"),
        primary_key=True,
    )
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)


class KnowledgeIndexProjection(Base):
    __tablename__ = "knowledge_index_projections"

    canonical_revision_id: Mapped[UUID] = mapped_column(
        ForeignKey("knowledge_canonical_revisions.id", ondelete="CASCADE"), primary_key=True
    )
    encoding_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    metadata_revision: Mapped[int] = mapped_column(Integer, primary_key=True)
    collection: Mapped[str] = mapped_column(String(100), nullable=False)
    point_ids: Mapped[list[str]] = mapped_column(ARRAY(PostgresUUID(as_uuid=False)), nullable=False)
    confirmed: Mapped[bool] = mapped_column(Boolean, server_default="true")
    cleanup_pending: Mapped[bool] = mapped_column(Boolean, server_default="false")
    write_operation_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True))
    artifact_kinds: Mapped[list[str]] = mapped_column(ARRAY(String(32)), server_default="{}")


class KnowledgeCompilationChange(Base):
    __tablename__ = "knowledge_compilation_changes"
    __table_args__ = (
        Index(
            "knowledge_compilation_pending",
            "knowledge_base_id",
            "created_at",
            postgresql_where=text("processed_at IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    knowledge_base_id: Mapped[UUID] = mapped_column(
        ForeignKey("knowledge_bases.id", ondelete="CASCADE")
    )
    document_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True))
    previous_revision_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True))
    canonical_revision_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class KnowledgeLibraryContribution(Base):
    __tablename__ = "knowledge_library_contributions"
    __table_args__ = (Index("knowledge_library_contribution_key", "knowledge_base_id", "key"),)

    canonical_revision_id: Mapped[UUID] = mapped_column(
        ForeignKey("knowledge_canonical_revisions.id", ondelete="CASCADE"), primary_key=True
    )
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    knowledge_base_id: Mapped[UUID] = mapped_column(
        ForeignKey("knowledge_bases.id", ondelete="CASCADE")
    )
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)


class KnowledgeLibraryArtifact(Base):
    __tablename__ = "knowledge_library_artifacts"
    __table_args__ = (
        Index("knowledge_library_artifact_history", "knowledge_base_id", "key", "created_at"),
        Index(
            "knowledge_library_artifact_one_active",
            "knowledge_base_id",
            "key",
            unique=True,
            postgresql_where=text("active"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    knowledge_base_id: Mapped[UUID] = mapped_column(
        ForeignKey("knowledge_bases.id", ondelete="CASCADE")
    )
    key: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(400))
    slug: Mapped[str | None] = mapped_column(String(200))
    origin: Mapped[str] = mapped_column(String(16))
    note: Mapped[str | None] = mapped_column(Text)
    previous_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True))
    content: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    collection: Mapped[str] = mapped_column(String(100), nullable=False)
    encoding_id: Mapped[str] = mapped_column(String(64), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    cleanup_pending: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class KnowledgeLibraryDependency(Base):
    __tablename__ = "knowledge_library_dependencies"
    __table_args__ = (Index("knowledge_library_dependency_revision", "canonical_revision_id"),)

    artifact_id: Mapped[UUID] = mapped_column(
        ForeignKey("knowledge_library_artifacts.id", ondelete="CASCADE"), primary_key=True
    )
    canonical_revision_id: Mapped[UUID] = mapped_column(
        ForeignKey("knowledge_canonical_revisions.id", ondelete="RESTRICT"), primary_key=True
    )
    source_revision_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)


class KnowledgeCitationRetention(Base):
    __tablename__ = "knowledge_citation_retention"

    canonical_revision_id: Mapped[UUID] = mapped_column(
        ForeignKey("knowledge_canonical_revisions.id", ondelete="CASCADE"), primary_key=True
    )


class KnowledgeProfileRebuild(Base):
    __tablename__ = "knowledge_profile_rebuilds"
    __table_args__ = (
        Index(
            "knowledge_profile_rebuilds_active_base",
            "knowledge_base_id",
            unique=True,
            postgresql_where=text("state IN ('queued', 'running')"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    knowledge_base_id: Mapped[UUID] = mapped_column(
        ForeignKey("knowledge_bases.id", ondelete="CASCADE")
    )
    profile: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    error: Mapped[str | None] = mapped_column(String(40))


class CanonicalBlock(Base):
    __tablename__ = "knowledge_canonical_blocks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["canonical_revision_id"], ["knowledge_canonical_revisions.id"], ondelete="RESTRICT"
        ),
        CheckConstraint("char_length(content_sha256) = 64", name="knowledge_canonical_block_sha"),
        CheckConstraint(
            "jsonb_typeof(source_location_json) = 'object'",
            name="knowledge_canonical_block_location_object",
        ),
    )
    canonical_revision_id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True), primary_key=True
    )
    block_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    source_location_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_ref: Mapped[str] = mapped_column(Text, nullable=False)

    @validates("source_location_json")
    def validate_source_location(self, _key: str, value: dict[str, Any]) -> dict[str, Any]:
        from pydantic import TypeAdapter

        from src.modules.knowledge.retrieval.contracts import SourceLocation

        return TypeAdapter(SourceLocation).validate_python(value).model_dump(mode="json")


class IndexGeneration(Base):
    __tablename__ = "knowledge_index_generations"
    __table_args__ = (
        CheckConstraint(
            "state IN ('building','ready','published','superseded','failed')",
            name="knowledge_generation_state",
        ),
        CheckConstraint(
            "char_length(manifest_sha256) = 64 AND jsonb_typeof(manifest_json) = 'object'",
            name="knowledge_generation_manifest",
        ),
    )
    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    manifest_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False, server_default="building")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class KnowledgeGenerationCatalog(Base):
    __tablename__ = "knowledge_generation_catalog"
    __table_args__ = (
        CheckConstraint(
            "id = 1 AND revision >= 0 AND high_water_mark >= 0",
            name="knowledge_generation_catalog_singleton",
        ),
        ForeignKeyConstraint(
            ["current_generation_id"], ["knowledge_index_generations.id"], ondelete="RESTRICT"
        ),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    revision: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    high_water_mark: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    current_generation_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True))


class KnowledgeResearchLease(Base):
    __tablename__ = "knowledge_research_leases"
    __table_args__ = (
        CheckConstraint("principal = 'agent-internal'", name="knowledge_research_lease_principal"),
        CheckConstraint(
            "jsonb_typeof(snapshot_json) = 'object'", name="knowledge_research_lease_snapshot"
        ),
        Index("knowledge_research_lease_expiry_idx", "expires_at"),
        Index("knowledge_research_lease_generation_idx", "generation_id"),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    principal: Mapped[str] = mapped_column(String(32), nullable=False)
    generation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("knowledge_index_generations.id", ondelete="RESTRICT")
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)


class GenerationCanonicalRevision(Base):
    __tablename__ = "knowledge_generation_canonical_revisions"
    __table_args__ = (
        Index("knowledge_generation_by_document", "document_id", "generation_id"),
        UniqueConstraint(
            "generation_id", "source_revision_id", name="knowledge_generation_source_unique"
        ),
        UniqueConstraint(
            "generation_id", "document_id", name="knowledge_generation_document_unique"
        ),
        ForeignKeyConstraint(
            ["canonical_revision_id", "document_id"],
            ["knowledge_canonical_revisions.id", "knowledge_canonical_revisions.document_id"],
            name="knowledge_generation_document_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["generation_id"], ["knowledge_index_generations.id"], ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["canonical_revision_id", "source_revision_id"],
            [
                "knowledge_canonical_revisions.id",
                "knowledge_canonical_revisions.source_revision_id",
            ],
            ondelete="RESTRICT",
        ),
    )
    generation_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    canonical_revision_id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True), primary_key=True
    )
    source_revision_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)

    document_id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True), nullable=False, server_default=FetchedValue()
    )
