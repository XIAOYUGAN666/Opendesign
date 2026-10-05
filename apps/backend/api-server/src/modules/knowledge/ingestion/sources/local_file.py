from __future__ import annotations

import hashlib
import mimetypes
import unicodedata
import zipfile
from dataclasses import replace
from pathlib import Path
from uuid import UUID

from src.modules.knowledge.artifacts.store import ArtifactStore, ArtifactStoreError, StagedSource
from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.provider_policy import MINERU_POLICY

_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_ZIP_MARKERS = {".docx": "word/", ".pptx": "ppt/", ".xlsx": "xl/"}


class LocalFileSourceError(RuntimeError):
    def __init__(self, category: KnowledgeErrorCategory) -> None:
        self.category = category
        super().__init__(category.value)


class LocalFileSource:
    def __init__(self, store: ArtifactStore) -> None:
        self.store = store

    def stage(self, job_id: UUID, selected_path: str) -> StagedSource:
        path = Path(selected_path)
        display_name = self.safe_display_name(selected_path)
        suffix = path.suffix.lower()
        if not display_name or suffix not in MINERU_POLICY.accepted_extensions:
            raise LocalFileSourceError(KnowledgeErrorCategory.UNSUPPORTED_FILE_TYPE)
        try:
            with path.open("rb") as source:
                prefix = source.read(65_536)
                if not prefix:
                    raise LocalFileSourceError(KnowledgeErrorCategory.FILE_EMPTY)
                if not self.matches_signature(path, suffix, prefix):
                    raise LocalFileSourceError(KnowledgeErrorCategory.UNSUPPORTED_FILE_TYPE)
                source.seek(0)
                staged = self.store.stage_source(job_id, source, suffix)
        except LocalFileSourceError:
            raise
        except (OSError, ArtifactStoreError) as error:
            raise LocalFileSourceError(self.safe_error_category(error)) from None

        identity = hashlib.sha256(
            ("local_file\0" + unicodedata.normalize("NFC", display_name).casefold()).encode()
        ).hexdigest()
        return replace(
            staged,
            display_name=display_name,
            source_identity_sha256=identity,
            source_mime_type=mimetypes.guess_type(display_name)[0] or "application/octet-stream",
        )

    @staticmethod
    def safe_display_name(selected_path: str) -> str:
        name = unicodedata.normalize("NFC", Path(selected_path).name)
        return name[:255] if name else "file"

    @staticmethod
    def matches_signature(path: Path, suffix: str, prefix: bytes) -> bool:
        if suffix == ".pdf":
            return prefix.startswith(b"%PDF-")
        if suffix == ".png":
            return prefix.startswith(b"\x89PNG\r\n\x1a\n")
        if suffix in {".jpg", ".jpeg"}:
            return prefix.startswith(b"\xff\xd8\xff")
        if suffix == ".jp2":
            return prefix.startswith(b"\x00\x00\x00\x0cjP  \r\n\x87\n")
        if suffix == ".webp":
            return len(prefix) >= 12 and prefix[:4] == b"RIFF" and prefix[8:12] == b"WEBP"
        if suffix == ".gif":
            return prefix.startswith((b"GIF87a", b"GIF89a"))
        if suffix == ".bmp":
            return prefix.startswith(b"BM")
        if suffix in {".doc", ".ppt", ".xls"}:
            return prefix.startswith(_OLE)
        if suffix in _ZIP_MARKERS:
            if not prefix.startswith(b"PK"):
                return False
            try:
                with zipfile.ZipFile(path) as archive:
                    names = archive.namelist()
            except (OSError, zipfile.BadZipFile):
                return False
            marker = _ZIP_MARKERS[suffix]
            return (
                len(names) <= 4096
                and "[Content_Types].xml" in names
                and any(name.startswith(marker) for name in names)
            )
        if suffix in {".html", ".htm"}:
            lowered = prefix.lstrip(b"\xef\xbb\xbf\x00\t\r\n ").lower()
            return any(
                marker in lowered for marker in (b"<!doctype html", b"<html", b"<head", b"<body")
            )
        return False

    @staticmethod
    def safe_error_category(error: OSError | ArtifactStoreError) -> KnowledgeErrorCategory:
        message = str(error)
        if "empty" in message:
            return KnowledgeErrorCategory.FILE_EMPTY
        if "exceeds" in message:
            return KnowledgeErrorCategory.SOURCE_EXCEEDS_LOCAL_LIMIT
        if "disk" in message or "space" in message:
            return KnowledgeErrorCategory.INSUFFICIENT_STORAGE
        if "changed" in message or "replaced" in message:
            return KnowledgeErrorCategory.FILE_CHANGED_DURING_COPY
        return KnowledgeErrorCategory.FILE_UNREADABLE
