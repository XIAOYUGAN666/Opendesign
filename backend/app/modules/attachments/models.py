from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

AttachmentKind = Literal["image", "pdf", "text"]
AttachmentStatus = Literal[
    "uploading",
    "stored",
    "processing",
    "ready",
    "rejected",
    "error",
    "deleted",
]


class AttachmentRenameRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=255)


@dataclass(frozen=True, slots=True)
class AttachmentRecord:
    attachment_id: str
    thread_id: str
    message_id: str | None
    original_name: str
    display_name: str
    kind: AttachmentKind
    mime_type: str
    size_bytes: int
    sha256: str
    status: AttachmentStatus
    storage_path: str
    thumbnail_path: str | None
    extracted_text_path: str | None
    page_count: int | None
    char_count: int | None
    model_input_mode: str | None
    error_message: str | None
    created_at: str
    updated_at: str
    deleted_at: str | None

    def to_dict(self) -> dict:
        return {
            "attachment_id": self.attachment_id,
            "thread_id": self.thread_id,
            "message_id": self.message_id,
            "original_name": self.original_name,
            "display_name": self.display_name,
            "kind": self.kind,
            "mime_type": self.mime_type,
            "size_bytes": self.size_bytes,
            "sha256": self.sha256,
            "status": self.status,
            "storage_path": self.storage_path,
            "thumbnail_path": self.thumbnail_path,
            "extracted_text_path": self.extracted_text_path,
            "page_count": self.page_count,
            "char_count": self.char_count,
            "model_input_mode": self.model_input_mode,
            "error_message": self.error_message,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "deleted_at": self.deleted_at,
        }
