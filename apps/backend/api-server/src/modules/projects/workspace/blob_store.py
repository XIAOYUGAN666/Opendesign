from __future__ import annotations

import hashlib
import os
import re
import shutil
import stat
from collections.abc import AsyncIterable, Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from uuid import UUID, uuid4

_BLOB_KEY_PATTERN = re.compile(
    r"workspace-sync/(?:snapshots|changesets|task-overlays)/[0-9a-f-]{36}/[0-9a-f-]{36}\.blob\Z"
)
_OWNED_PREFIX_PATTERN = re.compile(
    r"workspace-sync/(?:snapshots|changesets|task-overlays)/[0-9a-f-]{36}(?:/[0-9a-f-]{36}\.blob)?\Z"
)
_REPARSE_POINT_ATTRIBUTE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)


class BlobStoreError(RuntimeError):
    """A private blob-store operation failed without exposing a local path."""


@dataclass(frozen=True, slots=True)
class StagedBlob:
    key: str
    temporary_path: Path
    sha256: str
    size_bytes: int


@dataclass(frozen=True, slots=True)
class StoredBlob:
    key: str
    sha256: str
    size_bytes: int


class BlobStore:
    def __init__(self, data_root: Path) -> None:
        try:
            data_root.mkdir(parents=True, exist_ok=True)
            logical_root = data_root.resolve(strict=True)
            namespace_root = logical_root / "workspace-sync"
            namespace_root.mkdir(parents=True, exist_ok=True)
            namespace_status = os.lstat(namespace_root)
            if not stat.S_ISDIR(namespace_status.st_mode) or (
                getattr(namespace_status, "st_file_attributes", 0) & _REPARSE_POINT_ATTRIBUTE
            ):
                raise BlobStoreError("private blob storage is unavailable")
            self._owned_namespace_root = namespace_root.resolve(strict=True)
            if self._owned_namespace_root.name.casefold() != "workspace-sync":
                raise BlobStoreError("private blob storage is unavailable")
            self._root = self._owned_namespace_root.parent
        except BlobStoreError:
            raise
        except OSError as error:
            raise BlobStoreError("private blob storage is unavailable") from error
        if not self._root.is_dir():
            raise BlobStoreError("private blob storage is unavailable")

    @property
    def root(self) -> Path:
        return self._root

    @staticmethod
    def snapshot_entry_key(snapshot_id: UUID, entry_id: UUID) -> str:
        return f"workspace-sync/snapshots/{snapshot_id}/{entry_id}.blob"

    @staticmethod
    def changeset_operation_key(changeset_id: UUID, operation_id: UUID) -> str:
        return f"workspace-sync/changesets/{changeset_id}/{operation_id}.blob"

    @staticmethod
    def task_overlay_entry_key(task_id: UUID, entry_id: UUID) -> str:
        return f"workspace-sync/task-overlays/{task_id}/{entry_id}.blob"

    def stage_stream(self, key: str, chunks: Iterable[bytes], *, max_bytes: int) -> StagedBlob:
        target = self._blob_path(key)
        temporary_path = target.parent / f".{uuid4()}.tmp"
        digest = hashlib.sha256()
        size_bytes = 0
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            with temporary_path.open("xb") as temporary_file:
                for chunk in chunks:
                    if not isinstance(chunk, bytes):
                        raise BlobStoreError("blob stream must contain bytes")
                    size_bytes += len(chunk)
                    if size_bytes > max_bytes:
                        raise BlobStoreError("blob exceeds the workspace sync limit")
                    digest.update(chunk)
                    temporary_file.write(chunk)
                temporary_file.flush()
                os.fsync(temporary_file.fileno())
        except (BlobStoreError, OSError) as error:
            self._remove_file_if_owned(temporary_path)
            if isinstance(error, BlobStoreError):
                raise
            raise BlobStoreError("private blob storage is unavailable") from error
        return StagedBlob(key, temporary_path, digest.hexdigest(), size_bytes)

    async def stage_async_stream(
        self,
        key: str,
        chunks: AsyncIterable[bytes],
        *,
        max_bytes: int,
    ) -> StagedBlob:
        target = self._blob_path(key)
        temporary_path = target.parent / f".{uuid4()}.tmp"
        digest = hashlib.sha256()
        size_bytes = 0
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            with temporary_path.open("xb") as temporary_file:
                async for chunk in chunks:
                    if not isinstance(chunk, bytes):
                        raise BlobStoreError("blob stream must contain bytes")
                    size_bytes += len(chunk)
                    if size_bytes > max_bytes:
                        raise BlobStoreError("blob exceeds the workspace sync limit")
                    digest.update(chunk)
                    temporary_file.write(chunk)
                temporary_file.flush()
                os.fsync(temporary_file.fileno())
        except (BlobStoreError, OSError) as error:
            self._remove_file_if_owned(temporary_path)
            if isinstance(error, BlobStoreError):
                raise
            raise BlobStoreError("private blob storage is unavailable") from error
        return StagedBlob(
            temporary_path=temporary_path, key=key, sha256=digest.hexdigest(), size_bytes=size_bytes
        )

    def promote(self, staged: StagedBlob) -> StoredBlob:
        target = self._blob_path(staged.key)
        if not self._is_owned_path(staged.temporary_path):
            raise BlobStoreError("private blob staging is unavailable")
        try:
            os.replace(staged.temporary_path, target)
        except OSError as error:
            raise BlobStoreError("private blob storage is unavailable") from error
        return StoredBlob(staged.key, staged.sha256, staged.size_bytes)

    def discard(self, staged: StagedBlob) -> None:
        if not self._is_owned_path(staged.temporary_path):
            raise BlobStoreError("private blob staging is unavailable")
        self._remove_file_if_owned(staged.temporary_path)

    def read_exact(self, key: str, *, expected_size: int) -> bytes:
        target = self._blob_path(key)
        if expected_size < 0:
            raise BlobStoreError("expected blob size is invalid")
        try:
            if target.stat().st_size != expected_size:
                raise BlobStoreError("stored blob length does not match its metadata")
            with target.open("rb") as blob_file:
                content = blob_file.read(expected_size + 1)
        except BlobStoreError:
            raise
        except OSError as error:
            raise BlobStoreError("stored blob is unavailable") from error
        if len(content) != expected_size:
            raise BlobStoreError("stored blob length does not match its metadata")
        return content

    def exists(self, key: str) -> bool:
        try:
            return self._blob_path(key).is_file()
        except BlobStoreError:
            return False

    def cleanup_prefix(self, prefix: str) -> None:
        target = self._prefix_path(prefix)
        if not target.exists():
            return
        if not self._is_owned_path(target):
            raise BlobStoreError("private blob cleanup target is invalid")
        try:
            if target.is_dir():
                shutil.rmtree(target)
            else:
                target.unlink()
        except OSError as error:
            raise BlobStoreError("private blob cleanup failed") from error

    def delete(self, key: str) -> None:
        target = self._blob_path(key)
        try:
            target.unlink(missing_ok=True)
        except OSError as error:
            raise BlobStoreError("private blob cleanup failed") from error

    def _blob_path(self, key: str) -> Path:
        if not _BLOB_KEY_PATTERN.fullmatch(key):
            raise BlobStoreError("private blob key is invalid")
        return self._resolve_owned_relative_path(key)

    def _prefix_path(self, prefix: str) -> Path:
        if not _OWNED_PREFIX_PATTERN.fullmatch(prefix):
            raise BlobStoreError("private blob cleanup target is invalid")
        return self._resolve_owned_relative_path(prefix)

    def _resolve_owned_relative_path(self, relative_path: str) -> Path:
        pure_path = PurePosixPath(relative_path)
        if pure_path.is_absolute() or ".." in pure_path.parts:
            raise BlobStoreError("private blob key is invalid")
        candidate = self._root.joinpath(*pure_path.parts)
        if not self._is_owned_path(candidate):
            raise BlobStoreError("private blob key is invalid")
        return candidate

    def _is_owned_path(self, path: Path) -> bool:
        try:
            lexical_relative = path.relative_to(self._root)
            if (
                not lexical_relative.parts
                or lexical_relative.parts[0].casefold() != "workspace-sync"
            ):
                return False
            path.resolve(strict=False).relative_to(self._owned_namespace_root)
        except (OSError, ValueError):
            return False
        return True

    @staticmethod
    def _remove_file_if_owned(path: Path) -> None:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
