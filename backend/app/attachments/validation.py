from __future__ import annotations

from dataclasses import dataclass

MAX_ATTACHMENTS_PER_MESSAGE = 5
MAX_SINGLE_FILE_BYTES = 20 * 1024 * 1024
MAX_TOTAL_BYTES = 50 * 1024 * 1024

ALLOWED_BY_EXTENSION = {
    ".png": ("image", "image/png", b"\x89PNG\r\n\x1a\n"),
    ".jpg": ("image", "image/jpeg", b"\xff\xd8\xff"),
    ".jpeg": ("image", "image/jpeg", b"\xff\xd8\xff"),
    ".webp": ("image", "image/webp", None),
    ".pdf": ("pdf", "application/pdf", b"%PDF"),
    ".txt": ("text", "text/plain", None),
    ".md": ("text", "text/markdown", None),
    ".markdown": ("text", "text/markdown", None),
}


@dataclass(frozen=True, slots=True)
class UploadValidationResult:
    kind: str
    normalized_mime_type: str


def validate_upload(
    *,
    filename: str,
    mime_type: str,
    data: bytes,
    current_count: int,
    current_total_bytes: int,
) -> UploadValidationResult:
    suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if suffix not in ALLOWED_BY_EXTENSION:
        raise ValueError("unsupported attachment type")
    if current_count >= MAX_ATTACHMENTS_PER_MESSAGE:
        raise ValueError("too many attachments")
    if len(data) > MAX_SINGLE_FILE_BYTES:
        raise ValueError("single attachment too large")
    if current_total_bytes + len(data) > MAX_TOTAL_BYTES:
        raise ValueError("attachment total too large")

    kind, expected_mime, signature = ALLOWED_BY_EXTENSION[suffix]
    if mime_type and mime_type != expected_mime:
        raise ValueError("mime type does not match extension")
    if signature is not None and not data.startswith(signature):
        raise ValueError("file signature does not match type")
    if suffix == ".webp" and not (data[:4] == b"RIFF" and data[8:12] == b"WEBP"):
        raise ValueError("file signature does not match type")
    return UploadValidationResult(kind=kind, normalized_mime_type=expected_mime)
