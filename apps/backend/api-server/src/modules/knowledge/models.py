from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgresUUID
from sqlalchemy.orm import Mapped, mapped_column, validates

from src.infrastructure.database.base import Base
from src.modules.knowledge.enums import (
    DeletionState,
    DeletionTargetKind,
    DocumentState,
    IngestionStage,
    KnowledgeBaseState,
    KnowledgeErrorCategory,
    SourceKind,
    VersionPublishState,
)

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
        ForeignKeyConstraint(
            ["current_version_id", "id"],
            ["knowledge_document_versions.id", "knowledge_document_versions.document_id"],
            name="knowledge_documents_current_version_fk",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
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
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    revision: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    current_version_id: Mapped[UUID | None] = mapped_column(
        PostgresUUID(as_uuid=True), nullable=True
    )
    state: Mapped[DocumentState] = mapped_column(
        String(20), nullable=False, server_default="processing"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class KnowledgeDocumentVersion(Base):
    __tablename__ = "knowledge_document_versions"
    __table_args__ = (
        CheckConstraint("version_number > 0", name="knowledge_document_versions_number_positive"),
        CheckConstraint(
            "source_size_bytes >= 0", name="knowledge_document_versions_source_size_nonnegative"
        ),
        CheckConstraint(
            "segment_count >= 0", name="knowledge_document_versions_segment_count_nonnegative"
        ),
        CheckConstraint(
            "block_count >= 0 AND chunk_count >= 0 AND point_count >= 0",
            name="knowledge_document_versions_counts_nonnegative",
        ),
        CheckConstraint(
            "char_length(source_sha256) = 64", name="knowledge_document_versions_source_sha256"
        ),
        CheckConstraint(
            "char_length(content_fingerprint_sha256) = 64",
            name="knowledge_document_versions_content_sha256",
        ),
        CheckConstraint(
            "char_length(artifact_manifest_sha256) = 64",
            name="knowledge_document_versions_manifest_sha256",
        ),
        CheckConstraint(
            "publish_state IN ('pending', 'published', 'superseded', 'failed')",
            name="knowledge_document_versions_publish_state_check",
        ),
        CheckConstraint(
            "publish_state <> 'published' OR published_at IS NOT NULL",
            name="knowledge_document_versions_published_at_required",
        ),
        ForeignKeyConstraint(
            ["document_id"],
            ["knowledge_documents.id"],
            name="knowledge_document_versions_document_fk",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "id", "document_id", name="knowledge_document_versions_id_document_unique"
        ),
        UniqueConstraint(
            "document_id",
            "version_number",
            name="knowledge_document_versions_document_version_unique",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    document_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    source_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    content_fingerprint_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    source_mime_type: Mapped[str] = mapped_column(String(255), nullable=False)
    source_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    segmented: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    segment_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    mineru_model: Mapped[str] = mapped_column(String(100), nullable=False)
    mineru_output_version: Mapped[str] = mapped_column(String(100), nullable=False)
    artifact_manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    block_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    point_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    publish_state: Mapped[VersionPublishState] = mapped_column(
        String(16), nullable=False, server_default="pending"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class KnowledgeIngestionJob(Base):
    __tablename__ = "knowledge_ingestion_jobs"
    __table_args__ = (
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
            "terminal_at IS NULL OR full_source_url_private IS NULL",
            name="knowledge_ingestion_jobs_terminal_url_cleared",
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
            ["document_id"],
            ["knowledge_documents.id"],
            name="knowledge_ingestion_jobs_document_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["version_id"],
            ["knowledge_document_versions.id"],
            name="knowledge_ingestion_jobs_version_fk",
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
    version_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True), nullable=True)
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
    full_source_url_private: Mapped[str | None] = mapped_column(Text, nullable=True)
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


class KnowledgeChunkIdentity(Base):
    """Stable identity independent of immutable published document versions."""

    __tablename__ = "knowledge_chunk_identities"
    __table_args__ = (
        ForeignKeyConstraint(["document_id"], ["knowledge_documents.id"], ondelete="RESTRICT"),
        UniqueConstraint("id", "document_id", name="knowledge_chunk_id_document_unique"),
    )
    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    document_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class KnowledgeChunkVersion(Base):
    """A chunk's content, source links and eligibility in one immutable version."""

    __tablename__ = "knowledge_chunk_versions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["version_id", "document_id"],
            ["knowledge_document_versions.id", "knowledge_document_versions.document_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["chunk_id", "document_id"],
            ["knowledge_chunk_identities.id", "knowledge_chunk_identities.document_id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint("revision > 0", name="knowledge_chunk_revision_positive"),
        UniqueConstraint(
            "version_id", "content_asset_id", name="knowledge_chunk_versions_version_asset_unique"
        ),
        CheckConstraint(
            "point_kind IN ('text_chunk','image','chart','table','formula','code','auxiliary')",
            name="knowledge_chunk_kind_check",
        ),
        CheckConstraint("origin IN ('parsed','manual')", name="knowledge_chunk_origin_check"),
        CheckConstraint("char_length(input_sha256) = 64", name="knowledge_chunk_input_sha256"),
        Index("knowledge_chunk_versions_document_idx", "document_id", "version_id"),
    )
    version_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    chunk_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    document_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    content_asset_id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True), nullable=False, server_default=func.gen_random_uuid()
    )
    point_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    content_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    source_links_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    asset_ids_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    origin: Mapped[str] = mapped_column(String(12), nullable=False)
    input_sha256: Mapped[str] = mapped_column(String(64), nullable=False)


class KnowledgeMutation(Base):
    """Durable command identity and per-target outcome; never UI-owned state."""

    __tablename__ = "knowledge_mutations"
    __table_args__ = (
        ForeignKeyConstraint(["knowledge_base_id"], ["knowledge_bases.id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(
            ["document_id", "knowledge_base_id"],
            ["knowledge_documents.id", "knowledge_documents.knowledge_base_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["candidate_version_id", "document_id"],
            ["knowledge_document_versions.id", "knowledge_document_versions.document_id"],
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
    candidate_version_id: Mapped[UUID | None] = mapped_column(PostgresUUID(as_uuid=True))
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
    )
    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    knowledge_base_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    document_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    artifact_ref: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CanonicalRevision(Base):
    __tablename__ = "knowledge_canonical_revisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_revision_id"], ["knowledge_source_revisions.id"], ondelete="RESTRICT"
        ),
        CheckConstraint(
            "char_length(manifest_sha256) = 64", name="knowledge_canonical_manifest_sha"
        ),
        UniqueConstraint("id", "source_revision_id", name="knowledge_canonical_source_unique"),
    )
    id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), primary_key=True)
    source_revision_id: Mapped[UUID] = mapped_column(PostgresUUID(as_uuid=True), nullable=False)
    parser_version: Mapped[str] = mapped_column(String(255), nullable=False)
    normalizer_version: Mapped[str] = mapped_column(String(255), nullable=False)
    manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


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


class GenerationCanonicalRevision(Base):
    __tablename__ = "knowledge_generation_canonical_revisions"
    __table_args__ = (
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
