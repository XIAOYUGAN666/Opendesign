from __future__ import annotations

from enum import StrEnum


class KnowledgeBaseState(StrEnum):
    ACTIVE = "active"
    DELETING = "deleting"
    DELETE_FAILED = "delete_failed"
    DELETED = "deleted"


class DocumentState(StrEnum):
    PROCESSING = "processing"
    ACTIVE = "active"
    FAILED = "failed"
    DELETING = "deleting"
    DELETE_FAILED = "delete_failed"
    DELETED = "deleted"


class SourceKind(StrEnum):
    LOCAL_FILE = "local_file"
    DIRECT_FILE_URL = "direct_file_url"
    WEB_PAGE = "web_page"


class IngestionStage(StrEnum):
    ACCEPTED = "accepted"
    STAGED = "staged"
    CANCEL_REQUESTED = "cancel_requested"
    CANCELED = "canceled"
    SOURCE_PREPARED = "source_prepared"
    MINERU_SUBMITTED = "mineru_submitted"
    MINERU_PROCESSING = "mineru_processing"
    ARTIFACTS_SAVED = "artifacts_saved"
    NORMALIZED = "normalized"
    CHUNKED = "chunked"
    EMBEDDED = "embedded"
    QDRANT_STAGED = "qdrant_staged"
    COVERAGE_VERIFIED = "coverage_verified"
    PUBLISHED = "published"
    DUPLICATE = "duplicate"
    ACTION_REQUIRED = "action_required"
    RETRYABLE_FAILED = "retryable_failed"
    TERMINAL_FAILED = "terminal_failed"


class DeletionTargetKind(StrEnum):
    KNOWLEDGE_BASE = "knowledge_base"
    DOCUMENT = "document"


class DeletionState(StrEnum):
    DELETING = "deleting"
    DELETE_FAILED = "delete_failed"
    DELETED = "deleted"


class PointKind(StrEnum):
    TEXT_CHUNK = "text_chunk"
    IMAGE = "image"
    CHART = "chart"
    TABLE = "table"
    FORMULA = "formula"
    CODE = "code"
    AUXILIARY = "auxiliary"


class KnowledgeSearchErrorCode(StrEnum):
    RETRIEVAL_UNAVAILABLE = "retrieval_unavailable"
    KNOWLEDGE_SCOPE_INVALID = "knowledge_scope_invalid"
    KNOWLEDGE_SCOPE_EMPTY = "knowledge_scope_empty"
    SNAPSHOT_UNSTABLE = "snapshot_unstable"
    RESEARCH_CONTEXT_STALE = "research_context_stale"
    RESEARCH_CONTEXT_EXPIRED = "research_context_expired"
    RESEARCH_CONTEXT_UNAVAILABLE = "research_context_unavailable"
    EMBEDDING_UNAVAILABLE = "embedding_unavailable"
    QDRANT_UNAVAILABLE = "qdrant_unavailable"
    QDRANT_SCHEMA_MISMATCH = "qdrant_schema_mismatch"
    ARTIFACT_UNAVAILABLE = "artifact_unavailable"
    INVALID_VISUAL_ASSET = "invalid_visual_asset"
    REQUEST_TIMEOUT = "request_timeout"
    INTERNAL_FAILURE = "internal_failure"


class KnowledgeErrorCategory(StrEnum):
    UNSUPPORTED_FILE_TYPE = "unsupported_file_type"
    FILE_TOO_LARGE = "file_too_large"
    FILE_EMPTY = "file_empty"
    FILE_UNREADABLE = "file_unreadable"
    FILE_CHANGED_DURING_COPY = "file_changed_during_copy"
    SOURCE_EXCEEDS_LOCAL_LIMIT = "source_exceeds_local_limit"
    INSUFFICIENT_STORAGE = "insufficient_storage"
    DUPLICATE_CONTENT = "duplicate_content"
    PDF_SEGMENT_FAILED = "pdf_segment_failed"
    PDF_SINGLE_PAGE_TOO_LARGE = "pdf_single_page_too_large"
    OVERSIZE_REQUIRES_PDF = "oversize_requires_pdf"
    URL_INVALID = "url_invalid"
    URL_NOT_PUBLIC = "url_not_public"
    URL_REDIRECT_REJECTED = "url_redirect_rejected"
    URL_DOWNLOAD_TOO_LARGE = "url_download_too_large"
    WEBPAGE_FETCH_FAILED = "webpage_fetch_failed"
    WEBPAGE_OUTPUT_INCOMPLETE = "webpage_output_incomplete"
    MINERU_AUTH_FAILED = "mineru_auth_failed"
    MINERU_RATE_LIMITED = "mineru_rate_limited"
    MINERU_UNAVAILABLE = "mineru_unavailable"
    MINERU_PARSE_FAILED = "mineru_parse_failed"
    MINERU_OUTPUT_INVALID = "mineru_output_invalid"
    MINERU_OUTPUT_UNSUPPORTED = "mineru_output_unsupported"
    ARTIFACT_INTEGRITY_FAILED = "artifact_integrity_failed"
    OPENAI_AUTH_FAILED = "openai_auth_failed"
    OPENAI_RATE_LIMITED = "openai_rate_limited"
    OPENAI_UNAVAILABLE = "openai_unavailable"
    OPENROUTER_AUTH_FAILED = "openrouter_auth_failed"
    OPENROUTER_RATE_LIMITED = "openrouter_rate_limited"
    OPENROUTER_UNAVAILABLE = "openrouter_unavailable"
    OPENROUTER_BATCH_FAILED = "openrouter_batch_failed"
    VISUAL_EMBEDDING_FAILED = "visual_embedding_failed"
    QDRANT_UNAVAILABLE = "qdrant_unavailable"
    QDRANT_SCHEMA_MISMATCH = "qdrant_schema_mismatch"
    QDRANT_WRITE_FAILED = "qdrant_write_failed"
    COVERAGE_INCOMPLETE = "coverage_incomplete"
    DELETE_INCOMPLETE = "delete_incomplete"
