from __future__ import annotations

import re
from pathlib import Path
from uuid import uuid4

from app.modules.attachments.models import AttachmentCreate, AttachmentRecord
from app.modules.attachments.storage import AttachmentStorage
from app.platform.config import REPO_DIR

ALLOWED_MIME_TYPES = {
    "image/png",
    "image/jpeg",
    "image/webp",
    "application/pdf",
    "text/plain",
    "text/markdown",
}

MAX_ATTACHMENT_BYTES = 25 * 1024 * 1024


def default_attachment_root() -> Path:
    return REPO_DIR / ".run" / "attachments"


def safe_filename(filename: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", filename.strip())
    return cleaned.strip("._") or "attachment"


class AttachmentService:
    def __init__(self, root: Path | None = None) -> None:
        self.storage = AttachmentStorage(root or default_attachment_root())

    def create(self, *, thread_id: str, payload: AttachmentCreate) -> AttachmentRecord:
        if payload.mime_type not in ALLOWED_MIME_TYPES:
            raise ValueError(f"Unsupported attachment type: {payload.mime_type}")
        if len(payload.content) > MAX_ATTACHMENT_BYTES:
            raise ValueError("Attachment is larger than 25 MiB")
        attachment_id = uuid4().hex
        filename = safe_filename(payload.filename)
        storage_path = self.storage.files_dir / attachment_id / filename
        record = AttachmentRecord(
            attachment_id=attachment_id,
            thread_id=thread_id,
            filename=filename,
            mime_type=payload.mime_type,
            size_bytes=len(payload.content),
            storage_path=str(storage_path),
            virtual_path=f"/attachments/{attachment_id}/{filename}",
        )
        self.storage.write(record, payload.content)
        return record

    def read(self, attachment_id: str) -> AttachmentRecord:
        return self.storage.read(attachment_id)

    def read_bytes(self, attachment_id: str) -> bytes:
        return self.storage.read_bytes(attachment_id)

    def delete(self, attachment_id: str) -> None:
        self.storage.delete(attachment_id)

    def to_multimodal_block(self, attachment_id: str) -> dict[str, object]:
        record = self.read(attachment_id)
        base = {
            "source_type": "url",
            "url": f"/api/attachments/{record.attachment_id}",
            "mime_type": record.mime_type,
        }
        if record.mime_type.startswith("image/"):
            return {
                "type": "image",
                **base,
                "metadata": {"virtual_path": record.virtual_path, "filename": record.filename},
            }
        return {
            "type": "file",
            **base,
            "filename": record.filename,
            "metadata": {"virtual_path": record.virtual_path},
        }


_attachment_service: AttachmentService | None = None


def attachment_service() -> AttachmentService:
    global _attachment_service
    if _attachment_service is None:
        _attachment_service = AttachmentService()
    return _attachment_service
