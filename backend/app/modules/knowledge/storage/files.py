from __future__ import annotations

import hashlib
import mimetypes
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md", ".docx"}


@dataclass(slots=True)
class StoredKnowledgeFile:
    original_path: Path
    storage_path: Path
    display_name: str
    size_bytes: int
    content_hash: str
    mime_type: str


class KnowledgeFileStorage:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def copy_local_file(self, path: str | Path) -> StoredKnowledgeFile:
        source = Path(path)
        if not source.is_file():
            raise ValueError(f"文件不存在: {source}")
        self._ensure_supported(source.name)
        return self._write_bytes(source, source.read_bytes())

    async def save_upload(self, upload: UploadFile) -> StoredKnowledgeFile:
        filename = upload.filename or "upload"
        self._ensure_supported(filename)
        data = await upload.read()
        return self._write_bytes(Path(filename), data)

    def scan_directory(self, root: str | Path) -> list[Path]:
        base = Path(root)
        if not base.is_dir():
            raise ValueError(f"目录不存在: {base}")
        return sorted(
            path
            for path in base.rglob("*")
            if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
        )

    def _ensure_supported(self, name: str) -> None:
        suffix = Path(name).suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            raise ValueError(f"不支持的文件类型: {suffix or '(none)'}")

    def _write_bytes(self, original_path: Path, data: bytes) -> StoredKnowledgeFile:
        content_hash = hashlib.sha256(data).hexdigest()
        suffix = original_path.suffix.lower()
        storage_dir = self.root / content_hash[:2]
        storage_dir.mkdir(parents=True, exist_ok=True)
        storage_path = storage_dir / f"{content_hash}{suffix}"
        storage_path.write_bytes(data)
        mime_type = mimetypes.guess_type(original_path.name)[0] or "application/octet-stream"
        return StoredKnowledgeFile(
            original_path=original_path,
            storage_path=storage_path,
            display_name=original_path.name,
            size_bytes=len(data),
            content_hash=content_hash,
            mime_type=mime_type,
        )
