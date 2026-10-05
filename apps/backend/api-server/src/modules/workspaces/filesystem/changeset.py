from __future__ import annotations

import hashlib
import os
import stat
from dataclasses import dataclass
from pathlib import Path

from src.modules.workspaces.enums import WorkspaceChangeKind
from src.modules.workspaces.filesystem.limits import WorkspaceLimitExceeded, WorkspaceLimits
from src.modules.workspaces.filesystem.path_policy import WorkspacePathInvalid, WorkspacePathPolicy


class WorkspaceChangeSetInvalid(ValueError):
    """Changeset metadata does not describe a safe optimistic mutation."""


@dataclass(frozen=True, slots=True)
class SnapshotFile:
    relative_path: str
    casefolded_path_key: str
    sha256: str


@dataclass(frozen=True, slots=True)
class WorkspaceChangeSpec:
    kind: WorkspaceChangeKind
    relative_path: str
    baseline_sha256: str | None
    result_sha256: str | None
    size_bytes: int | None

    @property
    def casefolded_path_key(self) -> str:
        return self.relative_path.casefold()


@dataclass(frozen=True, slots=True)
class WorkspaceChangeConflict:
    code: str


def validate_changeset_operations(
    operations: tuple[WorkspaceChangeSpec, ...],
    snapshot_files: tuple[SnapshotFile, ...],
    *,
    limits: WorkspaceLimits | None = None,
) -> None:
    active_limits = limits or WorkspaceLimits()
    by_path = {entry.relative_path: entry for entry in snapshot_files}
    by_casefolded_path = {entry.casefolded_path_key: entry for entry in snapshot_files}
    seen_paths: set[str] = set()
    seen_casefolded_paths: set[str] = set()
    total_result_bytes = 0
    try:
        active_limits.validate_file_count(len(operations))
        for operation in operations:
            WorkspacePathPolicy.validate_relative_path(operation.relative_path)
            casefolded_path = operation.casefolded_path_key
            if operation.relative_path in seen_paths or casefolded_path in seen_casefolded_paths:
                raise WorkspaceChangeSetInvalid("changeset paths must be unique")
            seen_paths.add(operation.relative_path)
            seen_casefolded_paths.add(casefolded_path)

            snapshot_file = by_path.get(operation.relative_path)
            casefolded_snapshot_file = by_casefolded_path.get(casefolded_path)
            if operation.kind == WorkspaceChangeKind.ADD:
                if snapshot_file is not None or casefolded_snapshot_file is not None:
                    raise WorkspaceChangeSetInvalid("add target already exists in the snapshot")
                _validate_result(operation, active_limits)
                total_result_bytes += operation.size_bytes or 0
            elif operation.kind in {WorkspaceChangeKind.MODIFY, WorkspaceChangeKind.DELETE}:
                if snapshot_file is None or snapshot_file.casefolded_path_key != casefolded_path:
                    raise WorkspaceChangeSetInvalid("baseline target is not in the snapshot")
                if operation.baseline_sha256 != snapshot_file.sha256:
                    raise WorkspaceChangeSetInvalid("baseline hash does not match the snapshot")
                if operation.kind == WorkspaceChangeKind.MODIFY:
                    _validate_result(operation, active_limits)
                    total_result_bytes += operation.size_bytes or 0
                elif operation.result_sha256 is not None or operation.size_bytes is not None:
                    raise WorkspaceChangeSetInvalid("delete operations cannot contain result bytes")
            else:
                raise WorkspaceChangeSetInvalid("changeset operation kind is invalid")
        active_limits.validate_snapshot_size(total_result_bytes)
    except (WorkspaceLimitExceeded, WorkspacePathInvalid) as error:
        raise WorkspaceChangeSetInvalid("changeset metadata is outside the sync policy") from error


def revalidate_workspace_changes(
    root: Path,
    operations: tuple[WorkspaceChangeSpec, ...],
    snapshot_files: tuple[SnapshotFile, ...],
    *,
    limits: WorkspaceLimits | None = None,
) -> tuple[WorkspaceChangeConflict, ...]:
    active_limits = limits or WorkspaceLimits()
    snapshot_by_path = {entry.relative_path: entry for entry in snapshot_files}
    conflicts: list[WorkspaceChangeConflict] = []
    for operation in operations:
        expected = snapshot_by_path.get(operation.relative_path)
        try:
            matching_path = _casefolded_existing_path(root, operation.relative_path)
            if operation.kind == WorkspaceChangeKind.ADD:
                if matching_path is not None:
                    conflicts.append(WorkspaceChangeConflict("add_target_exists"))
            elif expected is None or matching_path is None:
                conflicts.append(WorkspaceChangeConflict("baseline_target_missing"))
            elif _sha256_regular_file(matching_path, active_limits) != expected.sha256:
                conflicts.append(WorkspaceChangeConflict("baseline_target_changed"))
        except (OSError, WorkspaceLimitExceeded, WorkspacePathInvalid):
            conflicts.append(WorkspaceChangeConflict("baseline_target_unsafe"))
    return tuple(conflicts)


def _validate_result(operation: WorkspaceChangeSpec, limits: WorkspaceLimits) -> None:
    if operation.result_sha256 is None or operation.size_bytes is None:
        raise WorkspaceChangeSetInvalid("content operation is missing a result")
    if len(operation.result_sha256) != 64 or any(
        character not in "0123456789abcdef" for character in operation.result_sha256
    ):
        raise WorkspaceChangeSetInvalid("result hash is invalid")
    limits.validate_file_size(operation.size_bytes)


def _casefolded_existing_path(root: Path, relative_path: str) -> Path | None:
    WorkspacePathPolicy.validate_relative_path(relative_path)
    current = root
    _require_safe_directory(current)
    parts = relative_path.split("/")
    for part in parts[:-1]:
        current = current / part
        if not current.exists():
            return None
        _require_safe_directory(current)
    target_casefolded = parts[-1].casefold()
    for candidate in current.iterdir():
        if candidate.name.casefold() == target_casefolded:
            status = os.lstat(candidate)
            if WorkspacePathPolicy.is_reparse_status(status):
                raise WorkspacePathInvalid("workspace path is invalid")
            return candidate
    return None


def _require_safe_directory(path: Path) -> None:
    status = os.lstat(path)
    if WorkspacePathPolicy.is_reparse_status(status) or not stat.S_ISDIR(status.st_mode):
        raise WorkspacePathInvalid("workspace path is invalid")


def _sha256_regular_file(path: Path, limits: WorkspaceLimits) -> str:
    before = os.lstat(path)
    if WorkspacePathPolicy.is_reparse_status(before) or not stat.S_ISREG(before.st_mode):
        raise WorkspacePathInvalid("workspace path is invalid")
    limits.validate_file_size(before.st_size)
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    after = os.lstat(path)
    if (
        before.st_dev,
        before.st_ino,
        before.st_size,
        before.st_mtime_ns,
    ) != (
        after.st_dev,
        after.st_ino,
        after.st_size,
        after.st_mtime_ns,
    ):
        raise WorkspacePathInvalid("workspace path is invalid")
    return digest.hexdigest()
