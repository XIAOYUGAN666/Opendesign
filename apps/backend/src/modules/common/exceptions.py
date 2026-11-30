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


class WorkspaceNotFound(ApiError):
    category = "WORKSPACE_NOT_FOUND"
    status_code = 404
    retryable = False


class WorkspaceArchived(ApiError):
    category = "WORKSPACE_ARCHIVED"
    status_code = 409
    retryable = False

    def __init__(self, workspace_id: UUID) -> None:
        super().__init__({"workspaceId": str(workspace_id)})


class WorkspaceUnavailable(ApiError):
    category = "WORKSPACE_UNAVAILABLE"
    status_code = 409
    retryable = True

    def __init__(self, workspace_id: UUID) -> None:
        super().__init__({"workspaceId": str(workspace_id)})


class WorkspaceBindingChanged(ApiError):
    category = "WORKSPACE_BINDING_CHANGED"
    status_code = 409
    retryable = True


class WorkspaceBusy(ApiError):
    category = "WORKSPACE_BUSY"
    status_code = 409
    retryable = True


class WorkspaceRunLeaseNotFound(ApiError):
    category = "WORKSPACE_RUN_LEASE_NOT_FOUND"
    status_code = 404
    retryable = False


class WorkspaceRunLeaseStateMismatch(ApiError):
    category = "WORKSPACE_RUN_LEASE_STATE_MISMATCH"
    status_code = 409
    retryable = True


class WorkspaceRunLeaseStale(ApiError):
    category = "WORKSPACE_RUN_LEASE_STALE"
    status_code = 409
    retryable = False


class WorkspaceRunLeaseTerminal(ApiError):
    category = "WORKSPACE_RUN_LEASE_TERMINAL"
    status_code = 409
    retryable = False


class WorkspaceSnapshotNotFound(ApiError):
    category = "WORKSPACE_SNAPSHOT_NOT_FOUND"
    status_code = 404
    retryable = False


class WorkspaceSnapshotEntryNotFound(ApiError):
    category = "WORKSPACE_SNAPSHOT_ENTRY_NOT_FOUND"
    status_code = 404
    retryable = False


class WorkspaceTaskNotFound(ApiError):
    category = "WORKSPACE_TASK_NOT_FOUND"
    status_code = 404
    retryable = False


class WorkspaceTaskExpired(ApiError):
    category = "WORKSPACE_TASK_EXPIRED"
    status_code = 410
    retryable = False


class WorkspaceTaskVersionMismatch(ApiError):
    category = "WORKSPACE_TASK_VERSION_MISMATCH"
    status_code = 409
    retryable = True


class WorkspaceTaskStageConflict(ApiError):
    category = "WORKSPACE_TASK_STAGE_CONFLICT"
    status_code = 409
    retryable = False


class WorkspaceTaskOverlayStageNotFound(ApiError):
    category = "WORKSPACE_TASK_OVERLAY_STAGE_NOT_FOUND"
    status_code = 404
    retryable = False


class WorkspaceChangeSetNotFound(ApiError):
    category = "WORKSPACE_CHANGESET_NOT_FOUND"
    status_code = 404
    retryable = False


class WorkspaceChangeOperationNotFound(ApiError):
    category = "WORKSPACE_CHANGE_OPERATION_NOT_FOUND"
    status_code = 404
    retryable = False


class WorkspaceChangeSetInvalid(ApiError):
    category = "WORKSPACE_CHANGESET_INVALID"
    status_code = 422
    retryable = False


class WorkspaceChangeContentInvalid(ApiError):
    category = "WORKSPACE_CHANGE_CONTENT_INVALID"
    status_code = 422
    retryable = True


class WorkspaceSyncConflict(ApiError):
    category = "WORKSPACE_SYNC_CONFLICT"
    status_code = 409
    retryable = True


class WorkspaceApplyRecoveryRequired(ApiError):
    category = "WORKSPACE_APPLY_RECOVERY_REQUIRED"
    status_code = 409
    retryable = False


class WorkspaceKindMismatch(ApiError):
    category = "WORKSPACE_KIND_MISMATCH"
    status_code = 409
    retryable = False

    def __init__(self, workspace_id: UUID) -> None:
        super().__init__({"workspaceId": str(workspace_id)})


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

    def __init__(self, existing_workspace_id: UUID) -> None:
        super().__init__({"existingWorkspaceId": str(existing_workspace_id)})
