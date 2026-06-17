from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AttachmentCreate:
    filename: str
    mime_type: str
    content: bytes


@dataclass(frozen=True, slots=True)
class AttachmentRecord:
    attachment_id: str
    thread_id: str
    filename: str
    mime_type: str
    size_bytes: int
    storage_path: str
    virtual_path: str
