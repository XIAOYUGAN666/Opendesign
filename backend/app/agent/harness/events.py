from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, Literal, TypedDict
from uuid import uuid4

HARNESS_EVENT_SCHEMA_VERSION = "2026-06-10.v1"
SECRET_KEYS = {"api_key", "apikey", "authorization", "password", "secret", "token"}
SECRET_KEY_FRAGMENTS = {
    "access",
    "api",
    "apikey",
    "authorization",
    "bearer",
    "client",
    "key",
    "password",
    "refresh",
    "secret",
    "token",
}
MAX_PREVIEW_CHARS = 512
MAX_STRING_CHARS = 256
MAX_MAPPING_ENTRIES = 50
MAX_SEQUENCE_ITEMS = 50
MAX_SANITIZE_DEPTH = 6
TRUNCATED_TEXT = "<truncated>"
SECRET_TEXT_KEY_PATTERN = (
    r"(?:[0-9A-Za-z]+[_-]+)*"
    r"(?:access[_-]?token|refresh[_-]?token|client[_-]?secret|"
    r"x-api-key|api[_-]?key|authorization|password|token|secret)"
)
JSON_SECRET_PATTERN = re.compile(
    rf"([\"'](?:{SECRET_TEXT_KEY_PATTERN})[\"']\s*:\s*[\"'])(.*?)([\"'])",
    re.IGNORECASE,
)
SECRET_ASSIGNMENT_PATTERN = re.compile(
    rf"\b({SECRET_TEXT_KEY_PATTERN})(\s*[:=]\s*)([^\r\n,;&}}\]]+)",
    re.IGNORECASE,
)
AUTH_ASSIGNMENT_PATTERN = re.compile(
    r"\b(authorization)(\s*[:=]\s*)([^\r\n,;&}\]]+)",
    re.IGNORECASE,
)
AUTH_TEXT_PATTERN = re.compile(
    r"\b(?:authorization\s*:\s*)?(?:bearer|basic)\s+[^\s,'\"}\]]+",
    re.IGNORECASE,
)
AUTH_TOKEN_PATTERN = re.compile(
    r"\b(?:bearer|basic)\s+[^\s,'\"}\]]+",
    re.IGNORECASE,
)
BARE_SECRET_TOKEN_PATTERN = re.compile(
    r"(?<![0-9A-Za-z_-])(?:"
    r"sk-(?:live|test|proj)-[0-9A-Za-z_-]{6,}|"
    r"ghp_[0-9A-Za-z_]{6,}|"
    r"xox[baprs]-[0-9A-Za-z-]{6,}|"
    r"AIza[0-9A-Za-z_-]{6,}"
    r")(?![0-9A-Za-z_-])"
)

HarnessEventStatus = Literal["started", "success", "error", "skipped"]


class HarnessEvent(TypedDict, total=False):
    event_id: str
    event_type: str
    schema_version: str
    timestamp: str
    thread_id: str
    run_id: str
    graph_id: str
    node_name: str | None
    middleware: str | None
    sequence: int
    parent_event_id: str | None
    status: str
    duration_ms: int | None
    input_summary: dict[str, Any]
    output_summary: dict[str, Any]
    error: dict[str, Any] | None
    recovery: dict[str, Any] | None
    state_diff: dict[str, Any] | None
    metadata: dict[str, Any]


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _normalize_key(key: object) -> str:
    return re.sub(r"[^0-9A-Za-z]", "", str(key)).lower()


def _is_secret_key(key: object) -> bool:
    normalized = _normalize_key(key)
    return normalized in SECRET_KEYS or any(
        fragment in normalized for fragment in SECRET_KEY_FRAGMENTS
    )


def _truncation_marker() -> dict[str, bool]:
    return {"_truncated": True}


def _truncate_string(value: str, max_string_chars: int | None) -> tuple[str, bool]:
    if max_string_chars is None or len(value) <= max_string_chars:
        return value, False
    if max_string_chars <= len(TRUNCATED_TEXT):
        return TRUNCATED_TEXT[:max_string_chars], True
    return value[: max_string_chars - len(TRUNCATED_TEXT)] + TRUNCATED_TEXT, True


def _redact_secret_text(value: str) -> str:
    redacted = JSON_SECRET_PATTERN.sub(r"\1<redacted>\3", value)
    if AUTH_TEXT_PATTERN.fullmatch(redacted.strip()):
        return "<redacted>"
    redacted = AUTH_ASSIGNMENT_PATTERN.sub(r"\1\2<redacted>", redacted)
    redacted = AUTH_TOKEN_PATTERN.sub("<redacted>", redacted)
    redacted = SECRET_ASSIGNMENT_PATTERN.sub(r"\1\2<redacted>", redacted)
    return BARE_SECRET_TOKEN_PATTERN.sub("<redacted>", redacted)


def _sanitize_mapping_key(key: object) -> str:
    return _redact_secret_text(str(key))


def _bounded_sanitize(
    value: Any,
    *,
    max_depth: int = MAX_SANITIZE_DEPTH,
    max_mapping_entries: int = MAX_MAPPING_ENTRIES,
    max_sequence_items: int = MAX_SEQUENCE_ITEMS,
    max_string_chars: int | None = MAX_STRING_CHARS,
    _depth: int = 0,
) -> tuple[Any, bool]:
    if _depth >= max_depth:
        return _truncation_marker(), True

    if isinstance(value, Mapping):
        sanitized: dict[str, Any] = {}
        truncated = False
        for index, (key, item) in enumerate(value.items()):
            if index >= max_mapping_entries:
                sanitized["_truncated"] = True
                truncated = True
                break

            key_text = _sanitize_mapping_key(key)
            if _is_secret_key(key):
                sanitized[key_text] = "<redacted>"
                continue

            sanitized_item, item_truncated = _bounded_sanitize(
                item,
                max_depth=max_depth,
                max_mapping_entries=max_mapping_entries,
                max_sequence_items=max_sequence_items,
                max_string_chars=max_string_chars,
                _depth=_depth + 1,
            )
            sanitized[key_text] = sanitized_item
            truncated = truncated or item_truncated
        return sanitized, truncated

    if isinstance(value, (list, tuple, set)):
        sanitized_items: list[Any] = []
        truncated = False
        for index, item in enumerate(value):
            if index >= max_sequence_items:
                sanitized_items.append(_truncation_marker())
                truncated = True
                break

            sanitized_item, item_truncated = _bounded_sanitize(
                item,
                max_depth=max_depth,
                max_mapping_entries=max_mapping_entries,
                max_sequence_items=max_sequence_items,
                max_string_chars=max_string_chars,
                _depth=_depth + 1,
            )
            sanitized_items.append(sanitized_item)
            truncated = truncated or item_truncated

        if isinstance(value, tuple):
            return tuple(sanitized_items), truncated
        return sanitized_items, truncated

    if isinstance(value, str):
        redacted = _redact_secret_text(value)
        return _truncate_string(redacted, max_string_chars)

    if isinstance(value, bytes):
        is_redacted = False
        try:
            decoded = value.decode("utf-8")
        except UnicodeDecodeError:
            decoded = None
        if decoded is not None:
            is_redacted = _redact_secret_text(decoded) != decoded
        if is_redacted:
            return f"<bytes len={len(value)} <redacted>>", False
        return f"<bytes len={len(value)}>", False

    if value is None or isinstance(value, (bool, int, float)):
        return value, False

    return f"<{type(value).__name__}>", False


def redact_mapping(value: dict[str, Any]) -> dict[str, Any]:
    sanitized, _ = _bounded_sanitize(value)
    return sanitized


def _summarize_mapping(value: dict[str, Any] | None) -> dict[str, Any]:
    sanitized, _ = _bounded_sanitize(value or {})
    return sanitized


def summarize_value(value: Any) -> dict[str, Any]:
    sanitized, sanitizer_truncated = _bounded_sanitize(value)
    text = repr(sanitized)
    preview_truncated = len(text) > MAX_PREVIEW_CHARS
    return {
        "type": "none" if value is None else type(value).__name__,
        "size": len(text),
        "truncated": sanitizer_truncated or preview_truncated,
        "preview": text[:MAX_PREVIEW_CHARS],
    }


class HarnessEventBuilder:
    def __init__(
        self,
        *,
        thread_id: str,
        run_id: str,
        graph_id: str,
        kernel_mode: str,
    ) -> None:
        self._thread_id = thread_id
        self._run_id = run_id
        self._graph_id = graph_id
        self._kernel_mode = kernel_mode
        self._sequence = 0
        self._last_event_id: str | None = None

    def build(
        self,
        event_type: str,
        *,
        node_name: str | None = None,
        middleware: str | None = None,
        status: HarnessEventStatus | str = "success",
        duration_ms: int | None = None,
        input_summary: dict[str, Any] | None = None,
        output_summary: dict[str, Any] | None = None,
        error: dict[str, Any] | None = None,
        recovery: dict[str, Any] | None = None,
        state_diff: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> HarnessEvent:
        self._sequence += 1
        event_id = f"hev_{uuid4().hex}"
        event_metadata = {
            **(metadata or {}),
            "kernel_mode": self._kernel_mode,
        }
        event: HarnessEvent = {
            "event_id": event_id,
            "event_type": event_type,
            "schema_version": HARNESS_EVENT_SCHEMA_VERSION,
            "timestamp": utc_now_iso(),
            "thread_id": self._thread_id,
            "run_id": self._run_id,
            "graph_id": self._graph_id,
            "node_name": node_name,
            "middleware": middleware,
            "sequence": self._sequence,
            "parent_event_id": self._last_event_id,
            "status": str(status),
            "duration_ms": duration_ms,
            "input_summary": _summarize_mapping(input_summary),
            "output_summary": _summarize_mapping(output_summary),
            "error": _summarize_mapping(error) if error else None,
            "recovery": _summarize_mapping(recovery) if recovery else None,
            "state_diff": _summarize_mapping(state_diff) if state_diff else None,
            "metadata": _summarize_mapping(event_metadata),
        }
        self._last_event_id = event_id
        return event
