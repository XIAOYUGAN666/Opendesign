from src.modules.common.exceptions import ApiError


class AttachmentNotFound(ApiError):
    category = "ATTACHMENT_NOT_FOUND"
    status_code = 404
    retryable = False


class AttachmentConflict(ApiError):
    category = "ATTACHMENT_STATE_CONFLICT"
    status_code = 409
    retryable = False


class AttachmentTooLarge(ApiError):
    category = "ATTACHMENT_BUDGET_EXCEEDED"
    status_code = 413
    retryable = False


class AttachmentIntegrityError(ApiError):
    category = "ATTACHMENT_INTEGRITY_ERROR"
    status_code = 409
    retryable = False


class ExtractionFailed(ApiError):
    category = "EXTRACTION_FAILED"
    status_code = 422
    retryable = False


class ExtractionTimeout(ExtractionFailed):
    category = "EXTRACTION_TIMEOUT"
    retryable = True
