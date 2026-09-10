from __future__ import annotations

from enum import StrEnum


class ProjectKind(StrEnum):
    MANAGED = "managed"
    LINKED = "linked"


class ProjectStatus(StrEnum):
    ACTIVE = "active"
    UNAVAILABLE = "unavailable"
    ARCHIVED = "archived"


class WorkspaceBindingStatus(StrEnum):
    ACTIVE = "active"
    UNAVAILABLE = "unavailable"
    MISSING = "missing"
    CHANGED = "changed"
    REVOKED = "revoked"
