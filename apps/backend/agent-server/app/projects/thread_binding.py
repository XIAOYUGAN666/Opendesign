from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID


GRAPH_ID = "agent"
PROJECT_METADATA_KEYS = frozenset(
    {
        "graph_id",
        "project_id",
        "workspace_binding_version",
        "archived",
        "title",
    }
)
UI_PATCH_KEYS = frozenset({"title", "archived"})
MIGRATION_PATCH_KEYS = frozenset({"project_id", "workspace_binding_version"})


@dataclass(frozen=True, slots=True)
class ThreadBinding:
    project_id: UUID
    workspace_binding_version: int


class ThreadBindingError(ValueError):
    """A safe, client-facing validation failure for Thread metadata."""

    def __init__(self, detail: str, *, code: str = "INVALID_THREAD_METADATA") -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


def _require_mapping(metadata: Mapping[str, Any] | object) -> Mapping[str, Any]:
    if not isinstance(metadata, Mapping):
        raise ThreadBindingError("metadata must be an object")
    return metadata


def _parse_binding_fields(metadata: Mapping[str, Any]) -> ThreadBinding:
    if metadata.get("graph_id") != GRAPH_ID:
        raise ThreadBindingError("graph_id must equal agent")

    project_id = metadata.get("project_id")
    if not isinstance(project_id, str):
        raise ThreadBindingError("project_id must be a UUID string")
    try:
        parsed_project_id = UUID(project_id)
    except ValueError as error:
        raise ThreadBindingError("project_id must be a UUID string") from error

    version = metadata.get("workspace_binding_version")
    if isinstance(version, bool) or not isinstance(version, int) or version <= 0:
        raise ThreadBindingError("workspace_binding_version must be a positive integer")

    return ThreadBinding(
        project_id=parsed_project_id,
        workspace_binding_version=version,
    )


def parse_thread_binding(
    metadata: Mapping[str, Any] | object,
    *,
    allow_extra_keys: bool = False,
) -> ThreadBinding:
    """Validate the Project-bound Thread metadata contract."""

    metadata = _require_mapping(metadata)
    if not allow_extra_keys:
        unknown_keys = set(metadata) - PROJECT_METADATA_KEYS
        if unknown_keys:
            raise ThreadBindingError(
                "unsupported metadata keys: " + ", ".join(sorted(unknown_keys))
            )

    if "project_id" not in metadata or "workspace_binding_version" not in metadata:
        raise ThreadBindingError("project_id and workspace_binding_version are required")

    binding = _parse_binding_fields(metadata)
    if "archived" in metadata and not isinstance(metadata["archived"], bool):
        raise ThreadBindingError("archived must be a boolean")
    if "title" in metadata and not isinstance(metadata["title"], str):
        raise ThreadBindingError("title must be a string")
    return binding


def binding_filter(binding: ThreadBinding) -> dict[str, str | int]:
    return {
        "graph_id": GRAPH_ID,
        "project_id": str(binding.project_id),
        "workspace_binding_version": binding.workspace_binding_version,
    }


def assert_binding_unchanged(
    existing_metadata: Mapping[str, Any] | object,
    attempted_binding: ThreadBinding,
) -> None:
    """Reject a Project or binding-version reassignment."""

    try:
        existing_binding = parse_thread_binding(
            existing_metadata,
            allow_extra_keys=True,
        )
    except ThreadBindingError as error:
        raise ThreadBindingError(
            "Project binding metadata is immutable",
            code="PROJECT_BINDING_IMMUTABLE",
        ) from error
    if existing_binding != attempted_binding:
        raise ThreadBindingError(
            "Project binding metadata is immutable",
            code="PROJECT_BINDING_IMMUTABLE",
        )


def validate_ui_patch(patch: Mapping[str, Any] | object) -> dict[str, Any]:
    """Validate the only metadata fields the UI may change."""

    patch = _require_mapping(patch)
    unknown_keys = set(patch) - UI_PATCH_KEYS
    if unknown_keys:
        raise ThreadBindingError("only title and archived may be updated")
    if "title" in patch and not isinstance(patch["title"], str):
        raise ThreadBindingError("title must be a string")
    if "archived" in patch and not isinstance(patch["archived"], bool):
        raise ThreadBindingError("archived must be a boolean")
    return dict(patch)


def validate_migration_patch(patch: Mapping[str, Any] | object) -> ThreadBinding:
    """Validate the narrow binding fields written by the migration job."""

    patch = _require_mapping(patch)
    if set(patch) != MIGRATION_PATCH_KEYS:
        raise ThreadBindingError(
            "migration may update only project binding metadata",
            code="MIGRATION_METADATA_INVALID",
        )
    return _parse_binding_fields({"graph_id": GRAPH_ID, **patch})

