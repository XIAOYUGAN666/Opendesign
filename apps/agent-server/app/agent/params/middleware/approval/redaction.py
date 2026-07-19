from __future__ import annotations

import re
from typing import Any


MAX_REDACTION_DEPTH = 20
REDACTED = "[REDACTED]"
REDACTED_MAX_DEPTH = "[REDACTED:MAX_DEPTH]"
_SECRET_KEY_PATTERN = re.compile(
    r"api[_-]?key|apikey|token|password|passwd|secret|authorization|cookie|credential",
    re.IGNORECASE,
)
_SECRET_ASSIGNMENT_PATTERN = re.compile(
    r"(?im)(\b(?:api[_-]?key|apikey|token|password|passwd|secret|authorization|cookie|credential)\b\s*[:=]\s*)(?:['\"][^'\"\r\n]*['\"]|[^\s,;]+)"
)
_BEARER_PATTERN = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")
_SK_TOKEN_PATTERN = re.compile(r"\bsk-[A-Za-z0-9_-]+\b", re.IGNORECASE)


def _redact_string(value: str) -> str:
    value = _SECRET_ASSIGNMENT_PATTERN.sub(r"\1" + REDACTED, value)
    value = _BEARER_PATTERN.sub("Bearer " + REDACTED, value)
    return _SK_TOKEN_PATTERN.sub(REDACTED, value)


def _should_mask_key(key: object) -> bool:
    return isinstance(key, str) and _SECRET_KEY_PATTERN.search(key) is not None


def redact_for_review(value: object, *, _depth: int = 0) -> object:
    """Return a deep redacted copy suitable for a remote approval reviewer."""
    if _depth >= MAX_REDACTION_DEPTH:
        return REDACTED_MAX_DEPTH
    if isinstance(value, dict):
        return {
            key: REDACTED
            if _should_mask_key(key)
            else redact_for_review(item, _depth=_depth + 1)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact_for_review(item, _depth=_depth + 1) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_for_review(item, _depth=_depth + 1) for item in value)
    if isinstance(value, set):
        return {redact_for_review(item, _depth=_depth + 1) for item in value}
    if isinstance(value, str):
        return _redact_string(value)
    return value


def sanitize_reason(reason: str) -> str:
    """Keep reviewer explanations concise while never returning credentials."""
    cleaned = _redact_string(reason).strip()
    return cleaned[:240] or "Automatic review requires approval."
