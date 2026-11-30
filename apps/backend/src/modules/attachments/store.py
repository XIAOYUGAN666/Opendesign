from __future__ import annotations

import hashlib
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO
from uuid import UUID

from src.modules.attachments.exceptions import AttachmentIntegrityError, AttachmentTooLarge


@dataclass(frozen=True)
class StoredObject:
    object_key: str
    size_bytes: int
    sha256: str


class AttachmentStore:
    """Private immutable objects. Display filenames never participate in storage paths."""

    def __init__(self, root: Path):
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, object_key: str) -> Path:
        if not re.fullmatch(r"[a-f0-9]{32}/(?:original|[a-f0-9]{32}\.md)", object_key):
            raise AttachmentIntegrityError()
        path = (self.root / object_key).resolve()
        if not path.is_relative_to(self.root):
            raise AttachmentIntegrityError()
        return path

    def put(self, attachment_id: UUID, source: BinaryIO, *, max_bytes: int) -> StoredObject:
        return self._put(f"{attachment_id.hex}/original", source, max_bytes=max_bytes)

    def put_derived(
        self, attachment_id: UUID, extraction_id: UUID, source: BinaryIO, *, max_bytes: int
    ) -> StoredObject:
        return self._put(f"{attachment_id.hex}/{extraction_id.hex}.md", source, max_bytes=max_bytes)

    def _put(self, key: str, source: BinaryIO, *, max_bytes: int) -> StoredObject:
        destination = self._path(key)
        destination.parent.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256()
        size = 0
        descriptor, temporary = tempfile.mkstemp(prefix=".upload-", dir=destination.parent)
        try:
            with os.fdopen(descriptor, "wb") as target:
                while chunk := source.read(min(1024 * 1024, max_bytes - size + 1)):
                    size += len(chunk)
                    if size > max_bytes:
                        raise AttachmentTooLarge()
                    digest.update(chunk)
                    target.write(chunk)
                target.flush()
                os.fsync(target.fileno())
            # Atomic no-replace publication on the same filesystem (NTFS/POSIX).
            os.link(temporary, destination)
        finally:
            Path(temporary).unlink(missing_ok=True)
        return StoredObject(key, size, digest.hexdigest())

    def open_verified(self, object_key: str, *, sha256: str) -> BinaryIO:
        try:
            stream = self._path(object_key).open("rb")
        except OSError:
            raise AttachmentIntegrityError() from None
        try:
            if hashlib.file_digest(stream, "sha256").hexdigest() != sha256:
                raise AttachmentIntegrityError()
            stream.seek(0)
            return stream
        except BaseException:
            stream.close()
            raise

    def remove(self, object_key: str) -> None:
        self._path(object_key).unlink(missing_ok=True)
