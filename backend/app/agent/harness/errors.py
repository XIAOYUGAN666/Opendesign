from __future__ import annotations

import re
from collections.abc import Container, Mapping
from enum import StrEnum
from typing import Any, Literal, TypedDict, cast
from uuid import uuid4

from app.agent.harness.events import _is_secret_key, _sanitize_string


class RecoveryAction(StrEnum):
    RETRY = "retry"
    FALLBACK = "fallback"
    REPAIR_AND_RETRY = "repair_and_retry"
    CONTINUE_WITH_ERROR_MESSAGE = "continue_with_error_message"
    INTERRUPT_FOR_USER = "interrupt_for_user"
    ABORT_RUN = "abort_run"
    DEAD_LETTER = "dead_letter"


HarnessErrorCategory = Literal[
    "model",
    "tool",
    "runtime",
    "middleware",
    "state",
    "extension",
    "interrupt",
]


class HarnessError(TypedDict):
    error_id: str
    category: HarnessErrorCategory
    code: str
    message: str
    retryable: bool
    recoverable_by_model: bool
    requires_user: bool
    safe_to_repeat: bool
    source: str
    raw_type: str
    raw_message: str
    metadata: dict[str, Any]


_KNOWN_CATEGORIES = frozenset(
    {
        "model",
        "tool",
        "runtime",
        "middleware",
        "state",
        "extension",
        "interrupt",
    }
)
_SOURCE_ALIASES = {
    "llm": "model",
    "provider": "model",
    "chat_model": "model",
    "tools": "tool",
    "graph": "runtime",
    "agent": "runtime",
}
_HTTP_STATUS_PATTERN = re.compile(r"\b(?:http\s*)?(?P<status>[45]\d{2})\b")
_TIMEOUT_MARKERS = ("timeout", "timed out")
_RATE_LIMIT_MARKERS = ("rate limit", "ratelimit", "too many requests")
_OVERLOAD_MARKERS = ("overloaded", "overload", "temporarily overloaded")
_TRANSPORT_MARKERS = (
    "connection error",
    "connection reset",
    "connecterror",
    "transport",
    "network",
    "socket",
    "broken pipe",
    "dns",
)
_AUTH_MARKER_PATTERN = re.compile(
    r"\b(?:"
    r"authentication|authorization|unauthorized|forbidden|permissions?|"
    r"credentials?|apikey"
    r")\b"
    r"|(?<![0-9a-z])api[\s_-]?key(?![0-9a-z])"
    r"|\baccess\s+denied\b"
)
_VALIDATION_MARKERS = (
    "validation",
    "schema",
    "missing required",
    "required field",
    "invalid input",
    "invalid argument",
    "parse",
    "parsing",
    "json decode",
    "pydantic",
)
_MAX_MESSAGE_CHARS = 1000
_MAX_METADATA_ENTRIES = 50
_MAX_METADATA_STRING_CHARS = 500
_MAX_METADATA_KEY_CHARS = 80
_METADATA_TRUNCATED_KEY = "_truncated"
_REDACTED_VALUE = "<redacted>"
_REDACTED_METADATA_KEY_PREFIX = "redacted_metadata_key"
_RESERVED_METADATA_KEYS = frozenset({"operation", _METADATA_TRUNCATED_KEY})


def classify_exception(
    exc: BaseException,
    *,
    source: str,
    operation: str,
    safe_to_repeat: bool | None = None,
    metadata: Mapping[str, Any] | None = None,
) -> HarnessError:
    category = _normalize_category(source)
    code = _classify_code(exc)
    retryable = _is_retryable_code(code)
    recoverable_by_model = code == "VALIDATION_ERROR"
    requires_user = code == "AUTH_REQUIRED"
    resolved_safe_to_repeat = _resolve_safe_to_repeat(
        category=category,
        retryable=retryable,
        safe_to_repeat=safe_to_repeat,
    )
    raw_type = _bounded_string(type(exc).__name__)
    raw_message = _bounded_string(str(exc))

    return {
        "error_id": f"harness_error_{uuid4().hex}",
        "category": category,
        "code": code,
        "message": raw_message or raw_type,
        "retryable": retryable,
        "recoverable_by_model": recoverable_by_model,
        "requires_user": requires_user,
        "safe_to_repeat": resolved_safe_to_repeat,
        "source": _bounded_string(source),
        "raw_type": raw_type,
        "raw_message": raw_message,
        "metadata": _metadata(operation=operation, metadata=metadata),
    }


def default_recovery_action(error: HarnessError) -> RecoveryAction:
    if error["requires_user"]:
        return RecoveryAction.INTERRUPT_FOR_USER
    if error["recoverable_by_model"]:
        if error["category"] == "tool" and not error["safe_to_repeat"]:
            return RecoveryAction.CONTINUE_WITH_ERROR_MESSAGE
        return RecoveryAction.REPAIR_AND_RETRY
    if error["retryable"] and error["safe_to_repeat"]:
        return RecoveryAction.RETRY
    if error["retryable"] and error["category"] == "tool":
        return RecoveryAction.CONTINUE_WITH_ERROR_MESSAGE
    if error["category"] == "interrupt":
        return RecoveryAction.INTERRUPT_FOR_USER
    return RecoveryAction.ABORT_RUN


def _normalize_category(source: str) -> HarnessErrorCategory:
    normalized = str(source or "").strip().lower().replace("-", "_")
    normalized = _SOURCE_ALIASES.get(normalized, normalized)
    if normalized in _KNOWN_CATEGORIES:
        return cast(HarnessErrorCategory, normalized)
    return "runtime"


def _classify_code(exc: BaseException) -> str:
    status_code = _status_code(exc)
    text = _exception_text(exc)

    if _is_auth_error(exc, status_code=status_code):
        return "AUTH_REQUIRED"
    if status_code == 429 or _has_marker(text, _RATE_LIMIT_MARKERS):
        return "RATE_LIMIT"
    if _is_provider_5xx(status_code=status_code, text=text):
        return "PROVIDER_5XX"
    if _has_auth_marker(text):
        return "AUTH_REQUIRED"
    if isinstance(exc, TimeoutError) or _has_marker(text, _TIMEOUT_MARKERS):
        return "TIMEOUT"
    if isinstance(exc, ConnectionError) or _has_marker(text, _TRANSPORT_MARKERS):
        return "TRANSPORT"
    if _is_validation_error(exc, text=text):
        return "VALIDATION_ERROR"
    return "UNKNOWN"


def _exception_text(exc: BaseException) -> str:
    parts = [
        type(exc).__name__,
        str(exc),
        str(getattr(exc, "code", "") or ""),
        str(getattr(exc, "error_code", "") or ""),
        str(getattr(exc, "lc_error_code", "") or ""),
        str(getattr(exc, "status_code", "") or ""),
        str(getattr(getattr(exc, "response", None), "status_code", "") or ""),
    ]
    return " ".join(parts).lower()


def _status_code(exc: BaseException) -> int | None:
    for value in (
        getattr(exc, "status_code", None),
        getattr(getattr(exc, "response", None), "status_code", None),
    ):
        try:
            if value is not None:
                return int(value)
        except (TypeError, ValueError):
            continue

    match = _HTTP_STATUS_PATTERN.search(_exception_text(exc))
    if match:
        return int(match.group("status"))
    return None


def _is_auth_error(
    exc: BaseException,
    *,
    status_code: int | None,
) -> bool:
    return isinstance(exc, PermissionError) or status_code in {401, 403}


def _has_auth_marker(text: str) -> bool:
    return _AUTH_MARKER_PATTERN.search(text) is not None


def _is_provider_5xx(*, status_code: int | None, text: str) -> bool:
    if status_code is not None and 500 <= status_code < 600:
        return True
    return _has_marker(text, _OVERLOAD_MARKERS)


def _is_validation_error(exc: BaseException, *, text: str) -> bool:
    return isinstance(exc, ValueError | TypeError) or _has_marker(
        text,
        _VALIDATION_MARKERS,
    )


def _has_marker(text: str, markers: tuple[str, ...]) -> bool:
    return any(marker in text for marker in markers)


def _is_retryable_code(code: str) -> bool:
    return code in {"RATE_LIMIT", "PROVIDER_5XX", "TIMEOUT", "TRANSPORT"}


def _resolve_safe_to_repeat(
    *,
    category: HarnessErrorCategory,
    retryable: bool,
    safe_to_repeat: bool | None,
) -> bool:
    if safe_to_repeat is not None:
        return safe_to_repeat
    if not retryable:
        return False
    return category == "model"


def _metadata(
    *,
    operation: str,
    metadata: Mapping[str, Any] | None,
) -> dict[str, Any]:
    result: dict[str, Any] = {"operation": _bounded_string(operation)}
    if not metadata:
        return result

    added_keys: list[str] = []
    truncated = False
    for key, value in metadata.items():
        candidate_key = _bounded_string(str(key), max_chars=_MAX_METADATA_KEY_CHARS)
        if candidate_key in _RESERVED_METADATA_KEYS:
            continue
        key_is_secret = _is_secret_key(key) or _is_secret_key(candidate_key)
        safe_key = _metadata_key(
            candidate_key,
            key_is_secret=key_is_secret,
            existing_keys=result.keys(),
        )
        if len(result) >= _MAX_METADATA_ENTRIES:
            if added_keys:
                result.pop(added_keys.pop(), None)
            truncated = True
            break
        if safe_key not in result:
            added_keys.append(safe_key)
        result[safe_key] = (
            _REDACTED_VALUE if key_is_secret else _metadata_value(value)
        )
    if truncated:
        result[_METADATA_TRUNCATED_KEY] = True
    return result


def _metadata_key(
    candidate_key: str,
    *,
    key_is_secret: bool,
    existing_keys: Container[str],
) -> str:
    base_key = (
        _REDACTED_METADATA_KEY_PREFIX
        if key_is_secret
        else candidate_key or "metadata_key"
    )
    if base_key not in existing_keys:
        return base_key

    index = 2
    while True:
        suffix = f"_{index}"
        prefix = base_key[: _MAX_METADATA_KEY_CHARS - len(suffix)]
        deduped_key = f"{prefix}{suffix}"
        if deduped_key not in existing_keys:
            return deduped_key
        index += 1


def _metadata_value(value: Any) -> Any:
    if value is None or isinstance(value, bool | int | float):
        return value
    if isinstance(value, str):
        return _bounded_string(value, max_chars=_MAX_METADATA_STRING_CHARS)
    if isinstance(value, Mapping):
        return {"type": type(value).__name__, "size": len(value)}
    if isinstance(value, (list, tuple, set, frozenset)):
        return {"type": type(value).__name__, "size": len(value)}
    return {"type": type(value).__name__}


def _bounded_string(
    value: str,
    *,
    max_chars: int = _MAX_MESSAGE_CHARS,
) -> str:
    sanitized, _ = _sanitize_string(value, max_chars)
    return sanitized
