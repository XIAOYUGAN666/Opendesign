from __future__ import annotations

import os
import shutil
from pathlib import Path


class AttachmentStorage:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(os.path.abspath(os.fspath(root)))

    def attachment_dir(self, thread_id: str, attachment_id: str) -> Path:
        self._validate_identifier(thread_id, "thread_id")
        self._validate_identifier(attachment_id, "attachment_id")
        return self.safe_relative_path(f"{thread_id}/{attachment_id}")

    def safe_relative_path(self, relative_path: str) -> Path:
        canonical_root = self.root.resolve()
        candidate = (canonical_root / relative_path).resolve()
        try:
            candidate.relative_to(canonical_root)
        except ValueError as exc:
            raise ValueError("Attachment path escapes storage root") from exc
        return candidate

    def write_bytes(self, relative_path: str, data: bytes) -> Path:
        path = self.safe_relative_path(relative_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def read_bytes(self, relative_path: str) -> bytes:
        return self.safe_relative_path(relative_path).read_bytes()

    def delete_thread(self, thread_id: str) -> None:
        self._validate_identifier(thread_id, "thread_id")
        path = self.safe_relative_path(thread_id)
        if path.exists():
            shutil.rmtree(path)

    def _validate_identifier(self, value: str, name: str) -> None:
        if value in {"", ".", ".."} or "/" in value or "\\" in value:
            raise ValueError(f"{name} is not a safe attachment storage identifier")
