from __future__ import annotations

from enum import StrEnum


class WorkspaceKind(StrEnum):
    MANAGED = "managed"
    LINKED = "linked"


class WorkspaceStatus(StrEnum):
    ACTIVE = "active"
    UNAVAILABLE = "unavailable"
    ARCHIVED = "archived"


class WorkspaceBindingStatus(StrEnum):
    ACTIVE = "active"
    UNAVAILABLE = "unavailable"
    MISSING = "missing"
    CHANGED = "changed"
    REVOKED = "revoked"


class WorkspaceSnapshotState(StrEnum):
    CAPTURING = "capturing"
    COMMITTED = "committed"
    INVALIDATED = "invalidated"


class WorkspaceRunLeaseState(StrEnum):
    PREPARING = "preparing"
    ACTIVE = "active"
    STAGING = "staging"
    APPLYING = "applying"
    COMPLETED = "completed"
    INTERRUPTED = "interrupted"
    ABORTED = "aborted"
    RECOVERY_REQUIRED = "recovery_required"


class WorkspaceChangeSetState(StrEnum):
    STAGING = "staging"
    READY = "ready"
    APPLYING = "applying"
    APPLIED = "applied"
    CONFLICTED = "conflicted"
    ABANDONED = "abandoned"
    EXPIRED = "expired"
    RECOVERY_REQUIRED = "recovery_required"


class WorkspaceChangeKind(StrEnum):
    ADD = "add"
    MODIFY = "modify"
    DELETE = "delete"


class WorkspaceTaskOverlayStageState(StrEnum):
    STAGING = "staging"
    SEALED = "sealed"
    ABANDONED = "abandoned"


class WorkspaceApplyJournalState(StrEnum):
    PREPARING = "preparing"
    APPLYING = "applying"
    COMMITTED = "committed"
    ROLLING_BACK = "rolling_back"
    RECOVERED = "recovered"
    RECOVERY_REQUIRED = "recovery_required"


class WorkspaceApplyJournalStepState(StrEnum):
    PREPARED = "prepared"
    APPLIED = "applied"
    ROLLED_BACK = "rolled_back"
