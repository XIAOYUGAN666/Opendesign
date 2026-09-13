from __future__ import annotations

from uuid import UUID

from src.modules.common.exceptions import ApiError


class KnowledgeBaseNotFound(ApiError):
    category = "KNOWLEDGE_BASE_NOT_FOUND"
    status_code = 404
    retryable = False


class KnowledgeBaseNotWritable(ApiError):
    category = "KNOWLEDGE_BASE_NOT_WRITABLE"
    status_code = 409
    retryable = False

    def __init__(self, knowledge_base_id: UUID) -> None:
        super().__init__({"knowledgeBaseId": str(knowledge_base_id)})


class KnowledgeDocumentNotFound(ApiError):
    category = "KNOWLEDGE_DOCUMENT_NOT_FOUND"
    status_code = 404
    retryable = False


class KnowledgeIngestionNotFound(ApiError):
    category = "KNOWLEDGE_INGESTION_NOT_FOUND"
    status_code = 404
    retryable = False


class KnowledgeIngestionStateMismatch(ApiError):
    category = "KNOWLEDGE_INGESTION_STATE_MISMATCH"
    status_code = 409
    retryable = False


class KnowledgeIngestionConfigurationRequired(ApiError):
    category = "KNOWLEDGE_INGESTION_CONFIGURATION_REQUIRED"
    status_code = 409
    retryable = False
