from __future__ import annotations

from dataclasses import dataclass

MAX_ATTACHMENTS_PER_MESSAGE = 5
MAX_SINGLE_FILE_BYTES = 20 * 1024 * 1024
MAX_TOTAL_BYTES = 50 * 1024 * 1024

ALLOWED_BY_EXTENSION = {
    ".png": ("image", "image/png", ("image/png",), b"\x89PNG\r\n\x1a\n"),
    ".jpg": ("image", "image/jpeg", ("image/jpeg",), b"\xff\xd8\xff"),
    ".jpeg": ("image", "image/jpeg", ("image/jpeg",), b"\xff\xd8\xff"),
    ".webp": ("image", "image/webp", ("image/webp",), None),
    ".pdf": ("pdf", "application/pdf", ("application/pdf",), b"%PDF"),
    ".txt": ("text", "text/plain", ("text/plain",), None),
    ".md": (
        "text",
        "text/markdown",
        ("text/markdown", "text/x-markdown", "text/plain"),
        None,
    ),
    ".markdown": (
        "text",
        "text/markdown",
        ("text/markdown", "text/x-markdown", "text/plain"),
        None,
    ),
}


@dataclass(frozen=True, slots=True)
class UploadValidationResult:
    kind: str
    normalized_mime_type: str


def _normalize_mime_type(mime_type: str) -> str:
    return mime_type.split(";", 1)[0].strip().lower()


def _looks_like_binary_text(data: bytes) -> bool:
    if b"\x00" in data:
        return True
    if not data:
        return False

    allowed_control_bytes = {0x09, 0x0A, 0x0D}
    disallowed_control_count = sum(
        1 for byte in data if byte < 0x20 and byte not in allowed_control_bytes
    )
    return disallowed_control_count > 0 and disallowed_control_count / len(data) >= 1 / 32


def validate_upload(
    *,
    filename: str,
    mime_type: str,
    data: bytes,
    current_count: int,
    current_total_bytes: int,
    max_single_file_bytes: int = MAX_SINGLE_FILE_BYTES,
) -> UploadValidationResult:
    suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if suffix not in ALLOWED_BY_EXTENSION:
        raise ValueError("unsupported attachment type")
    if current_count >= MAX_ATTACHMENTS_PER_MESSAGE:
        raise ValueError("too many attachments")
    if len(data) > max_single_file_bytes:
        raise ValueError("single attachment too large")
    if current_total_bytes + len(data) > MAX_TOTAL_BYTES:
        raise ValueError("attachment total too large")

    kind, expected_mime, allowed_mimes, signature = ALLOWED_BY_EXTENSION[suffix]
    normalized_input_mime = _normalize_mime_type(mime_type) if mime_type else ""
    if normalized_input_mime and normalized_input_mime not in allowed_mimes:
        raise ValueError("mime type does not match extension")
    if signature is not None and not data.startswith(signature):
        raise ValueError("file signature does not match type")
    if suffix == ".webp" and not (data[:4] == b"RIFF" and data[8:12] == b"WEBP"):
        raise ValueError("file signature does not match type")
    if kind == "text":
        if _looks_like_binary_text(data):
            raise ValueError("text attachment appears to be binary")
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("text attachment must be utf-8 decodable") from exc
    return UploadValidationResult(kind=kind, normalized_mime_type=expected_mime)
