from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable
from dataclasses import dataclass

from src.modules.workspaces.enums import WorkspaceChangeKind
from src.modules.workspaces.filesystem.changeset import (
    SnapshotFile,
    WorkspaceChangeSetInvalid,
    WorkspaceChangeSpec,
    validate_changeset_operations,
)
from src.modules.workspaces.filesystem.limits import WorkspaceLimits
from src.modules.workspaces.filesystem.path_policy import WorkspacePathPolicy

_SHA256_PATTERN = re.compile(r"[0-9a-f]{64}\Z")


class TaskOverlayError(ValueError):
    """An overlay path or content record failed workspace policy validation."""


@dataclass(frozen=True, slots=True)
class ValidatedTaskOverlayContent:
    relative_path: str
    casefolded_path_key: str
    sha256: str
    size_bytes: int


@dataclass(frozen=True, slots=True)
class TaskOverlayEntrySpec:
    kind: WorkspaceChangeKind
    relative_path: str
    baseline_sha256: str | None
    result_sha256: str | None
    size_bytes: int | None
    blob_key: str | None


def compose_task_overlay(
    base_files: tuple[SnapshotFile, ...],
    previous_entries: tuple[TaskOverlayEntrySpec, ...],
    operations: tuple[WorkspaceChangeSpec, ...],
    *,
    staged_blob_keys: dict[str, str],
    limits: WorkspaceLimits | None = None,
) -> tuple[TaskOverlayEntrySpec, ...]:
    active_limits = limits or WorkspaceLimits()
    try:
        base_paths = validate_task_overlay_paths(entry.relative_path for entry in base_files)
        del base_paths
        previous_paths = validate_task_overlay_paths(
            entry.relative_path for entry in previous_entries
        )
        del previous_paths
        validate_task_overlay_paths(operation.relative_path for operation in operations)
        base_by_path = {entry.relative_path: entry for entry in base_files}
        previous_by_path = {entry.relative_path: entry for entry in previous_entries}
        if len(base_by_path) != len(base_files) or len(previous_by_path) != len(previous_entries):
            raise TaskOverlayError("overlay paths must be unique")

        effective_by_path = dict(base_by_path)
        for entry in previous_entries:
            base = base_by_path.get(entry.relative_path)
            if entry.kind == WorkspaceChangeKind.ADD:
                if base is not None or entry.baseline_sha256 is not None:
                    raise TaskOverlayError("overlay add does not match its base snapshot")
            elif (
                base is None
                or entry.baseline_sha256 != base.sha256
                or entry.kind not in {WorkspaceChangeKind.MODIFY, WorkspaceChangeKind.DELETE}
            ):
                raise TaskOverlayError("overlay entry does not match its base snapshot")
            if entry.kind == WorkspaceChangeKind.DELETE:
                effective_by_path.pop(entry.relative_path, None)
            else:
                if (
                    entry.result_sha256 is None
                    or entry.size_bytes is None
                    or entry.blob_key is None
                ):
                    raise TaskOverlayError("overlay content metadata is incomplete")
                effective_by_path[entry.relative_path] = SnapshotFile(
                    relative_path=entry.relative_path,
                    casefolded_path_key=entry.relative_path.casefold(),
                    sha256=entry.result_sha256,
                )

        validate_changeset_operations(
            operations, tuple(effective_by_path.values()), limits=active_limits
        )
        content_paths = {
            operation.relative_path
            for operation in operations
            if operation.kind != WorkspaceChangeKind.DELETE
        }
        if set(staged_blob_keys) != content_paths:
            raise TaskOverlayError("overlay staged blob mapping is incomplete")

        composed = dict(previous_by_path)
        for operation in operations:
            base = base_by_path.get(operation.relative_path)
            previous = previous_by_path.get(operation.relative_path)
            if operation.kind == WorkspaceChangeKind.DELETE and base is None:
                composed.pop(operation.relative_path, None)
                continue

            if operation.kind == WorkspaceChangeKind.ADD:
                kind = WorkspaceChangeKind.MODIFY if base is not None else WorkspaceChangeKind.ADD
            elif operation.kind == WorkspaceChangeKind.MODIFY:
                kind = (
                    WorkspaceChangeKind.ADD
                    if base is None and previous is not None
                    else WorkspaceChangeKind.MODIFY
                )
            else:
                kind = WorkspaceChangeKind.DELETE

            if kind == WorkspaceChangeKind.ADD:
                baseline_sha256 = None
            elif base is not None:
                baseline_sha256 = base.sha256
            else:
                baseline_sha256 = None if previous is None else previous.baseline_sha256
            is_delete = operation.kind == WorkspaceChangeKind.DELETE
            composed[operation.relative_path] = TaskOverlayEntrySpec(
                kind=kind,
                relative_path=operation.relative_path,
                baseline_sha256=baseline_sha256,
                result_sha256=None if is_delete else operation.result_sha256,
                size_bytes=None if is_delete else operation.size_bytes,
                blob_key=None if is_delete else staged_blob_keys[operation.relative_path],
            )

        return tuple(composed[path] for path in sorted(composed))
    except WorkspaceChangeSetInvalid as error:
        raise TaskOverlayError("overlay delta does not match the effective task files") from error


def validate_task_overlay_content(
    relative_path: str,
    content: bytes,
    *,
    expected_sha256: str,
    limits: WorkspaceLimits | None = None,
) -> ValidatedTaskOverlayContent:
    workspace_limits = limits or WorkspaceLimits()
    _validate_overlay_path(relative_path)
    try:
        workspace_limits.validate_relative_path(relative_path)
        workspace_limits.validate_file_size(len(content))
    except (TypeError, UnicodeError, ValueError) as error:
        raise TaskOverlayError("overlay content violates workspace policy") from error

    digest = hashlib.sha256(content).hexdigest()
    if not _SHA256_PATTERN.fullmatch(expected_sha256) or digest != expected_sha256:
        raise TaskOverlayError("overlay content digest does not match")

    return ValidatedTaskOverlayContent(
        relative_path=relative_path,
        casefolded_path_key=relative_path.casefold(),
        sha256=digest,
        size_bytes=len(content),
    )


def validate_task_overlay_paths(relative_paths: Iterable[str]) -> tuple[str, ...]:
    seen: set[str] = set()
    normalized: list[str] = []
    for relative_path in relative_paths:
        key = _validate_overlay_path(relative_path)
        if key in seen:
            raise TaskOverlayError("overlay paths collide under case folding")
        seen.add(key)
        normalized.append(key)
    return tuple(normalized)


def _validate_overlay_path(relative_path: str) -> str:
    try:
        WorkspacePathPolicy.validate_relative_path(relative_path)
    except (TypeError, UnicodeError, ValueError) as error:
        raise TaskOverlayError("overlay path violates workspace policy") from error

    path_parts = tuple(relative_path.split("/"))
    for index in range(1, len(path_parts)):
        if WorkspacePathPolicy.is_excluded(path_parts[:index], is_directory=True):
            raise TaskOverlayError("overlay path is excluded by workspace policy")
    if WorkspacePathPolicy.is_excluded(path_parts, is_directory=False):
        raise TaskOverlayError("overlay path is excluded by workspace policy")
    return relative_path.casefold()
