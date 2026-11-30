from __future__ import annotations

from typing import ClassVar
from uuid import UUID

from src.modules.common.exceptions import ApiError
from src.modules.knowledge.enums import KnowledgeSearchErrorCode


class KnowledgeBaseNotFound(ApiError):
    category = "KNOWLEDGE_BASE_NOT_FOUND"
    status_code = 404
    retryable = False


class KnowledgeRevisionConflict(ApiError):
    category = "KNOWLEDGE_REVISION_CONFLICT"
    status_code = 409
    retryable = False


class KnowledgeChunkContentInvalid(ApiError):
    category = "KNOWLEDGE_CHUNK_CONTENT_INVALID"
    status_code = 422
    retryable = False


class KnowledgeMetadataInvalid(ApiError):
    category = "KNOWLEDGE_METADATA_INVALID"
    status_code = 422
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


class KnowledgeOperationNotFound(ApiError):
    category = "KNOWLEDGE_OPERATION_NOT_FOUND"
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


class KnowledgeSearchFailure(ApiError):
    category = "KNOWLEDGE_SEARCH_FAILED"

    _HTTP: ClassVar[dict[KnowledgeSearchErrorCode, tuple[int, bool]]] = {
        KnowledgeSearchErrorCode.RETRIEVAL_UNAVAILABLE: (503, True),
        KnowledgeSearchErrorCode.KNOWLEDGE_SCOPE_INVALID: (422, False),
        KnowledgeSearchErrorCode.KNOWLEDGE_SCOPE_EMPTY: (422, False),
        KnowledgeSearchErrorCode.SNAPSHOT_UNSTABLE: (409, False),
        KnowledgeSearchErrorCode.RESEARCH_CONTEXT_STALE: (409, False),
        KnowledgeSearchErrorCode.RESEARCH_CONTEXT_EXPIRED: (409, False),
        KnowledgeSearchErrorCode.RESEARCH_CONTEXT_UNAVAILABLE: (404, False),
        KnowledgeSearchErrorCode.EMBEDDING_UNAVAILABLE: (503, True),
        KnowledgeSearchErrorCode.QDRANT_UNAVAILABLE: (503, True),
        KnowledgeSearchErrorCode.QDRANT_SCHEMA_MISMATCH: (409, False),
        KnowledgeSearchErrorCode.ARTIFACT_UNAVAILABLE: (503, True),
        KnowledgeSearchErrorCode.INVALID_VISUAL_ASSET: (422, False),
        KnowledgeSearchErrorCode.REQUEST_TIMEOUT: (504, True),
        KnowledgeSearchErrorCode.INTERNAL_FAILURE: (500, True),
    }

    def __init__(self, code: KnowledgeSearchErrorCode | str) -> None:
        safe_code = KnowledgeSearchErrorCode(code)
        self.status_code, self.retryable = self._HTTP[safe_code]
        super().__init__({"code": safe_code.value})
