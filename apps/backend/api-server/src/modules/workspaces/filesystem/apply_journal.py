from __future__ import annotations

import os
import stat
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from uuid import UUID

from src.modules.workspaces.enums import WorkspaceChangeKind
from src.modules.workspaces.filesystem.path_policy import WorkspacePathInvalid, WorkspacePathPolicy


class WorkspaceApplyError(RuntimeError):
    """A local Workspace mutation could not be completed safely."""


@dataclass(frozen=True, slots=True)
class ApplyOperation:
    ordinal: int
    kind: WorkspaceChangeKind
    relative_path: str
    content: bytes | None
    baseline_sha256: str | None = None
    result_sha256: str | None = None


class WorkspaceApplyExecutor:
    def apply(self, root: Path, changeset_id: UUID, operation: ApplyOperation) -> None:
        target = self._target(root, operation.relative_path)
        reserved = target.parent / f".opendesign-apply-{changeset_id}-{operation.ordinal}"
        backup = reserved.with_suffix(".backup")
        staged = reserved.with_suffix(".new")
        if reserved.exists() or backup.exists() or staged.exists():
            raise WorkspaceApplyError("reserved apply artifact already exists")

        try:
            if operation.kind == WorkspaceChangeKind.ADD:
                if target.exists():
                    raise WorkspaceApplyError("add target already exists")
                self._require_result_content(operation)
                self._write_staged(staged, operation.content)
                os.replace(staged, target)
            elif operation.kind == WorkspaceChangeKind.MODIFY:
                self._require_regular_file(target)
                self._require_baseline(target, operation)
                self._require_result_content(operation)
                self._write_staged(staged, operation.content)
                os.replace(target, backup)
                os.replace(staged, target)
            elif operation.kind == WorkspaceChangeKind.DELETE:
                self._require_regular_file(target)
                self._require_baseline(target, operation)
                os.replace(target, backup)
            else:
                raise WorkspaceApplyError("unknown workspace change kind")
        except (OSError, WorkspacePathInvalid) as error:
            raise WorkspaceApplyError("workspace mutation failed") from error

    def cleanup(self, root: Path, changeset_id: UUID, operation: ApplyOperation) -> None:
        target = self._target(root, operation.relative_path)
        reserved = target.parent / f".opendesign-apply-{changeset_id}-{operation.ordinal}"
        for artifact in (reserved.with_suffix(".backup"), reserved.with_suffix(".new")):
            try:
                artifact.unlink(missing_ok=True)
            except OSError as error:
                raise WorkspaceApplyError("workspace cleanup failed") from error

    def rollback(self, root: Path, changeset_id: UUID, operation: ApplyOperation) -> None:
        """Restore one uncommitted operation only when the on-disk evidence is exact."""
        target = self._target(root, operation.relative_path)
        reserved = target.parent / f".opendesign-apply-{changeset_id}-{operation.ordinal}"
        backup = reserved.with_suffix(".backup")
        staged = reserved.with_suffix(".new")
        state = self._recovery_state(target, backup, staged, operation)
        try:
            if state == "original":
                staged.unlink(missing_ok=True)
            elif state == "applied":
                if operation.kind == WorkspaceChangeKind.ADD:
                    target.unlink()
                else:
                    os.replace(backup, target)
            else:
                raise WorkspaceApplyError("workspace apply evidence is ambiguous")
            self.cleanup(root, changeset_id, operation)
        except OSError as error:
            raise WorkspaceApplyError("workspace rollback failed") from error

    @staticmethod
    def _require_result_content(operation: ApplyOperation) -> None:
        if operation.content is None or operation.result_sha256 is None:
            raise WorkspaceApplyError("workspace result metadata is invalid")
        if sha256(operation.content).hexdigest() != operation.result_sha256:
            raise WorkspaceApplyError("workspace result content changed")

    @staticmethod
    def _require_baseline(target: Path, operation: ApplyOperation) -> None:
        if operation.baseline_sha256 is None:
            raise WorkspaceApplyError("workspace baseline metadata is invalid")
        if WorkspaceApplyExecutor._file_sha256(target) != operation.baseline_sha256:
            raise WorkspaceApplyError("workspace baseline changed")

    def _recovery_state(
        self,
        target: Path,
        backup: Path,
        staged: Path,
        operation: ApplyOperation,
    ) -> str:
        target_sha256 = self._file_sha256_or_none(target)
        backup_sha256 = self._file_sha256_or_none(backup)
        staged_sha256 = self._file_sha256_or_none(staged)
        baseline = operation.baseline_sha256
        result = operation.result_sha256
        if operation.kind == WorkspaceChangeKind.ADD:
            if result is None:
                return "ambiguous"
            if target_sha256 is None and backup_sha256 is None and staged_sha256 in {None, result}:
                return "original"
            if target_sha256 == result and backup_sha256 is None and staged_sha256 is None:
                return "applied"
            return "ambiguous"
        if operation.kind == WorkspaceChangeKind.MODIFY:
            if baseline is None or result is None:
                return "ambiguous"
            if (
                target_sha256 == baseline
                and backup_sha256 is None
                and staged_sha256 in {None, result}
            ):
                return "original"
            if target_sha256 == result and backup_sha256 == baseline and staged_sha256 is None:
                return "applied"
            return "ambiguous"
        if operation.kind == WorkspaceChangeKind.DELETE:
            if baseline is None:
                return "ambiguous"
            if target_sha256 == baseline and backup_sha256 is None and staged_sha256 is None:
                return "original"
            if target_sha256 is None and backup_sha256 == baseline and staged_sha256 is None:
                return "applied"
        return "ambiguous"

    @staticmethod
    def _file_sha256(path: Path) -> str:
        digest = WorkspaceApplyExecutor._file_sha256_or_none(path)
        if digest is None:
            raise WorkspaceApplyError("workspace file is missing")
        return digest

    @staticmethod
    def _file_sha256_or_none(path: Path) -> str | None:
        try:
            status = os.lstat(path)
        except FileNotFoundError:
            return None
        if WorkspacePathPolicy.is_reparse_status(status) or not stat.S_ISREG(status.st_mode):
            raise WorkspaceApplyError("workspace path is invalid")
        digest = sha256()
        try:
            with path.open("rb") as source:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    digest.update(chunk)
        except OSError as error:
            raise WorkspaceApplyError("workspace file is unavailable") from error
        return digest.hexdigest()

    @staticmethod
    def _write_staged(path: Path, content: bytes | None) -> None:
        if content is None:
            raise WorkspaceApplyError("content is required for this workspace operation")
        with path.open("xb") as staged:
            staged.write(content)
            staged.flush()
            os.fsync(staged.fileno())

    @staticmethod
    def _target(root: Path, relative_path: str) -> Path:
        WorkspacePathPolicy.validate_relative_path(relative_path)
        WorkspaceApplyExecutor._require_safe_directory(root)
        current = root
        parts = relative_path.split("/")
        for part in parts[:-1]:
            current = current / part
            if not current.exists():
                raise WorkspaceApplyError("workspace parent is missing")
            WorkspaceApplyExecutor._require_safe_directory(current)
        return current / parts[-1]

    @staticmethod
    def _require_safe_directory(path: Path) -> None:
        status = os.lstat(path)
        if WorkspacePathPolicy.is_reparse_status(status) or not stat.S_ISDIR(status.st_mode):
            raise WorkspacePathInvalid("workspace path is invalid")

    @staticmethod
    def _require_regular_file(path: Path) -> None:
        status = os.lstat(path)
        if WorkspacePathPolicy.is_reparse_status(status) or not stat.S_ISREG(status.st_mode):
            raise WorkspacePathInvalid("workspace path is invalid")
