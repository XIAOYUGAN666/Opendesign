from __future__ import annotations

import hashlib
import json
import os
import stat
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO
from uuid import UUID, uuid4

from src.modules.common.exceptions import ApiError
from src.modules.workspaces.filesystem.blob_store import BlobStore, BlobStoreError, StagedBlob
from src.modules.workspaces.filesystem.limits import WorkspaceLimitExceeded, WorkspaceLimits
from src.modules.workspaces.filesystem.path_policy import WorkspacePathInvalid, WorkspacePathPolicy


class WorkspaceSnapshotChanged(ApiError):
    """The workspace was not a stable, capturable source tree."""

    category = "WORKSPACE_SNAPSHOT_CHANGED"
    status_code = 409
    retryable = True


@dataclass(frozen=True, slots=True)
class WorkspaceSnapshotEntryCapture:
    id: UUID
    ordinal: int
    relative_path: str
    casefolded_path_key: str
    sha256: str
    size_bytes: int
    blob_key: str


@dataclass(frozen=True, slots=True)
class WorkspaceSnapshotCapture:
    entries: tuple[WorkspaceSnapshotEntryCapture, ...]
    manifest_digest: str


@dataclass(frozen=True, slots=True)
class _FileCandidate:
    relative_path: str
    casefolded_path_key: str
    size_bytes: int
    mtime_ns: int
    device: int
    inode: int


class WorkspaceSnapshotCapturer:
    def __init__(
        self,
        blob_store: BlobStore,
        *,
        limits: WorkspaceLimits | None = None,
        path_policy: WorkspacePathPolicy | None = None,
        before_second_enumeration: Callable[[], None] | None = None,
    ) -> None:
        self._blob_store = blob_store
        self._limits = limits or WorkspaceLimits()
        self._path_policy = path_policy or WorkspacePathPolicy()
        self._before_second_enumeration = before_second_enumeration

    @property
    def blob_store(self) -> BlobStore:
        return self._blob_store

    def capture(self, root: Path, *, snapshot_id: UUID) -> WorkspaceSnapshotCapture:
        staged_blobs: list[StagedBlob] = []
        try:
            candidates = self._enumerate(root)
            entries: list[WorkspaceSnapshotEntryCapture] = []
            for ordinal, candidate in enumerate(candidates):
                entry_id = uuid4()
                key = self._blob_store.snapshot_entry_key(snapshot_id, entry_id)
                staged_blob = self._copy_candidate(root, candidate, key)
                staged_blobs.append(staged_blob)
                entries.append(
                    WorkspaceSnapshotEntryCapture(
                        id=entry_id,
                        ordinal=ordinal,
                        relative_path=candidate.relative_path,
                        casefolded_path_key=candidate.casefolded_path_key,
                        sha256=staged_blob.sha256,
                        size_bytes=staged_blob.size_bytes,
                        blob_key=key,
                    )
                )
            if self._before_second_enumeration is not None:
                self._before_second_enumeration()
            if self._enumerate(root) != candidates:
                raise WorkspaceSnapshotChanged()
            self._verify_staged_contents(root, entries)
            for staged_blob in staged_blobs:
                self._blob_store.promote(staged_blob)
            manifest_digest = self._manifest_digest(entries)
            return WorkspaceSnapshotCapture(tuple(entries), manifest_digest)
        except (WorkspacePathInvalid, WorkspaceLimitExceeded, WorkspaceSnapshotChanged):
            self._cleanup_snapshot(snapshot_id)
            raise
        except (BlobStoreError, OSError) as error:
            self._cleanup_snapshot(snapshot_id)
            raise WorkspaceSnapshotChanged() from error

    def cleanup(self, snapshot_id: UUID) -> None:
        self._cleanup_snapshot(snapshot_id)

    def _enumerate(self, root: Path) -> tuple[_FileCandidate, ...]:
        try:
            root_status = os.lstat(root)
        except OSError as error:
            raise WorkspaceSnapshotChanged() from error
        if not stat.S_ISDIR(root_status.st_mode) or self._path_policy.is_reparse_status(
            root_status
        ):
            raise WorkspaceSnapshotChanged()

        candidates: list[_FileCandidate] = []
        casefolded_paths: set[str] = set()
        total_size = 0
        for candidate in self._walk_directory(root, ()):
            if candidate.casefolded_path_key in casefolded_paths:
                raise WorkspacePathInvalid("casefolded workspace path collision")
            casefolded_paths.add(candidate.casefolded_path_key)
            candidates.append(candidate)
            total_size += candidate.size_bytes
            self._limits.validate_file_count(len(candidates))
            self._limits.validate_snapshot_size(total_size)
        return tuple(candidates)

    def _walk_directory(
        self,
        directory: Path,
        parts: tuple[str, ...],
    ) -> Iterator[_FileCandidate]:
        try:
            entries = sorted(
                os.scandir(directory),
                key=lambda entry: (entry.name.casefold(), entry.name),
            )
        except OSError as error:
            raise WorkspaceSnapshotChanged() from error
        for entry in entries:
            relative_parts = (*parts, entry.name)
            relative_path = "/".join(relative_parts)
            self._path_policy.validate_relative_path(relative_path)
            try:
                entry_status = entry.stat(follow_symlinks=False)
            except OSError as error:
                raise WorkspaceSnapshotChanged() from error
            if self._path_policy.is_reparse_status(entry_status):
                continue
            if stat.S_ISDIR(entry_status.st_mode):
                if not self._path_policy.is_excluded(relative_parts, is_directory=True):
                    yield from self._walk_directory(Path(entry.path), relative_parts)
                continue
            if not stat.S_ISREG(entry_status.st_mode) or self._path_policy.is_excluded(
                relative_parts,
                is_directory=False,
            ):
                continue
            self._limits.validate_file_size(entry_status.st_size)
            yield _FileCandidate(
                relative_path=relative_path,
                casefolded_path_key=relative_path.casefold(),
                size_bytes=entry_status.st_size,
                mtime_ns=entry_status.st_mtime_ns,
                device=entry_status.st_dev,
                inode=entry_status.st_ino,
            )

    def _copy_candidate(
        self,
        root: Path,
        candidate: _FileCandidate,
        key: str,
    ) -> StagedBlob:
        source = root.joinpath(*candidate.relative_path.split("/"))
        try:
            before = self._candidate_from_status(candidate.relative_path, os.lstat(source))
            if not self._matches_candidate(candidate, before):
                raise WorkspaceSnapshotChanged()
            with source.open("rb") as source_file:
                descriptor_status = os.fstat(source_file.fileno())
                if not self._matches_candidate(
                    candidate,
                    self._candidate_from_status(candidate.relative_path, descriptor_status),
                ):
                    raise WorkspaceSnapshotChanged()
                staged_blob = self._blob_store.stage_stream(
                    key,
                    self._read_chunks(source_file),
                    max_bytes=self._limits.max_file_bytes,
                )
            after = self._candidate_from_status(candidate.relative_path, os.lstat(source))
        except OSError as error:
            raise WorkspaceSnapshotChanged() from error
        if (
            not self._matches_candidate(candidate, after)
            or staged_blob.size_bytes != candidate.size_bytes
        ):
            raise WorkspaceSnapshotChanged()
        return staged_blob

    def _verify_staged_contents(
        self,
        root: Path,
        entries: list[WorkspaceSnapshotEntryCapture],
    ) -> None:
        """Ensure the staged bytes still equal every local file at pass two.

        Metadata alone cannot observe a same-size write whose timestamp is
        restored between the two enumerations.  Rehashing before promotion
        keeps that race fail-closed without trusting the sandbox or exposing
        the local root beyond this API owner.
        """

        for entry in entries:
            source = root.joinpath(*entry.relative_path.split("/"))
            try:
                before = os.lstat(source)
                if not stat.S_ISREG(before.st_mode) or self._path_policy.is_reparse_status(before):
                    raise WorkspaceSnapshotChanged()
                digest = hashlib.sha256()
                size_bytes = 0
                with source.open("rb") as source_file:
                    descriptor = os.fstat(source_file.fileno())
                    if not stat.S_ISREG(descriptor.st_mode):
                        raise WorkspaceSnapshotChanged()
                    for chunk in self._read_chunks(source_file):
                        size_bytes += len(chunk)
                        digest.update(chunk)
                after = os.lstat(source)
            except OSError as error:
                raise WorkspaceSnapshotChanged() from error
            if (
                self._path_policy.is_reparse_status(after)
                or not stat.S_ISREG(after.st_mode)
                or after.st_size != entry.size_bytes
                or size_bytes != entry.size_bytes
                or digest.hexdigest() != entry.sha256
            ):
                raise WorkspaceSnapshotChanged()

    @staticmethod
    def _read_chunks(source_file: BinaryIO) -> Iterator[bytes]:
        while chunk := source_file.read(1024 * 1024):
            yield chunk

    @staticmethod
    def _candidate_from_status(relative_path: str, status: os.stat_result) -> _FileCandidate:
        return _FileCandidate(
            relative_path=relative_path,
            casefolded_path_key=relative_path.casefold(),
            size_bytes=status.st_size,
            mtime_ns=status.st_mtime_ns,
            device=status.st_dev,
            inode=status.st_ino,
        )

    @staticmethod
    def _matches_candidate(candidate: _FileCandidate, observed: _FileCandidate) -> bool:
        if (
            candidate.relative_path != observed.relative_path
            or candidate.size_bytes != observed.size_bytes
            or candidate.mtime_ns != observed.mtime_ns
        ):
            return False
        if candidate.device and candidate.inode and observed.device and observed.inode:
            return candidate.device == observed.device and candidate.inode == observed.inode
        return True

    def _cleanup_snapshot(self, snapshot_id: UUID) -> None:
        try:
            self._blob_store.cleanup_prefix(f"workspace-sync/snapshots/{snapshot_id}")
        except BlobStoreError:
            pass

    @staticmethod
    def _manifest_digest(entries: list[WorkspaceSnapshotEntryCapture]) -> str:
        manifest = [
            {
                "ordinal": entry.ordinal,
                "relativePath": entry.relative_path,
                "casefoldedPathKey": entry.casefolded_path_key,
                "sha256": entry.sha256,
                "sizeBytes": entry.size_bytes,
            }
            for entry in entries
        ]
        encoded = json.dumps(manifest, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()
