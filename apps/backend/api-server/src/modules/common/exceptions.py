from __future__ import annotations

from uuid import UUID


class ApiError(Exception):
    category = "API_CONTRACT_VIOLATION"
    status_code = 500
    retryable = True
    details: dict[str, object]

    def __init__(self, details: dict[str, object] | None = None) -> None:
        self.details = details or {}


class ApiAuthenticationRequired(ApiError):
    category = "API_AUTHENTICATION_REQUIRED"
    status_code = 401
    retryable = False


class ApiAuthorizationDenied(ApiError):
    category = "API_AUTHORIZATION_DENIED"
    status_code = 403
    retryable = False


class ApiDatabaseUnavailable(ApiError):
    category = "API_DATABASE_UNAVAILABLE"
    status_code = 503
    retryable = True


class ApiContractViolation(ApiError):
    category = "API_CONTRACT_VIOLATION"
    status_code = 422
    retryable = False


class WorkspaceSelectionInvalid(ApiError):
    category = "WORKSPACE_SELECTION_INVALID"
    status_code = 422
    retryable = True

    def __init__(self, reason: str) -> None:
        super().__init__({"reason": reason})


class ProjectNotFound(ApiError):
    category = "PROJECT_NOT_FOUND"
    status_code = 404
    retryable = False


class ProjectArchived(ApiError):
    category = "PROJECT_ARCHIVED"
    status_code = 409
    retryable = False

    def __init__(self, project_id: UUID) -> None:
        super().__init__({"projectId": str(project_id)})


class ProjectUnavailable(ApiError):
    category = "PROJECT_UNAVAILABLE"
    status_code = 409
    retryable = True

    def __init__(self, project_id: UUID) -> None:
        super().__init__({"projectId": str(project_id)})


class WorkspaceBindingChanged(ApiError):
    category = "WORKSPACE_BINDING_CHANGED"
    status_code = 409
    retryable = True


class ProjectKindMismatch(ApiError):
    category = "PROJECT_KIND_MISMATCH"
    status_code = 409
    retryable = False

    def __init__(self, project_id: UUID) -> None:
        super().__init__({"projectId": str(project_id)})


class WorkspaceIntentExpired(ApiError):
    category = "WORKSPACE_INTENT_EXPIRED"
    status_code = 409
    retryable = True


class WorkspaceIntentConsumed(ApiError):
    category = "WORKSPACE_INTENT_CONSUMED"
    status_code = 409
    retryable = True


class WorkspaceRootAlreadyBound(ApiError):
    category = "WORKSPACE_ROOT_ALREADY_BOUND"
    status_code = 409
    retryable = False

    def __init__(self, existing_project_id: UUID) -> None:
        super().__init__({"existingProjectId": str(existing_project_id)})
