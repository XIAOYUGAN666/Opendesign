from __future__ import annotations

import re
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
AUTH_TEXT_PATTERN = re.compile(
    r"\b(?:authorization\s*:\s*)?(?:bearer|basic)\s+[^\s,'\"}\]]+",
    re.IGNORECASE,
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


def _redact_string(value: str, *, max_string_chars: int | None = None) -> str:
    if AUTH_TEXT_PATTERN.search(value):
        return "<redacted>"
    if max_string_chars is not None and len(value) > max_string_chars:
        return value[:max_string_chars]
    return value


def _redact_value(value: Any, *, max_string_chars: int | None = None) -> Any:
    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            key_text = str(key)
            if _is_secret_key(key):
                redacted[key_text] = "<redacted>"
            else:
                redacted[key_text] = _redact_value(
                    item, max_string_chars=max_string_chars
                )
        return redacted
    if isinstance(value, list):
        return [
            _redact_value(item, max_string_chars=max_string_chars) for item in value
        ]
    if isinstance(value, tuple):
        return tuple(
            _redact_value(item, max_string_chars=max_string_chars) for item in value
        )
    if isinstance(value, set):
        return {
            _redact_value(item, max_string_chars=max_string_chars) for item in value
        }
    if isinstance(value, str):
        return _redact_string(value, max_string_chars=max_string_chars)
    return value


def redact_mapping(value: dict[str, Any]) -> dict[str, Any]:
    return _redact_value(value)


def _summarize_mapping(value: dict[str, Any] | None) -> dict[str, Any]:
    return _redact_value(value or {}, max_string_chars=MAX_PREVIEW_CHARS)


def summarize_value(value: Any) -> dict[str, Any]:
    redacted = _redact_value(value)
    text = repr(redacted)
    truncated = len(text) > MAX_PREVIEW_CHARS
    return {
        "type": "none" if value is None else type(value).__name__,
        "size": len(text),
        "truncated": truncated,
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
            "error": redact_mapping(error) if error else None,
            "recovery": redact_mapping(recovery) if recovery else None,
            "state_diff": _summarize_mapping(state_diff) if state_diff else None,
            "metadata": {
                **redact_mapping(metadata or {}),
                "kernel_mode": self._kernel_mode,
            },
        }
        self._last_event_id = event_id
        return event
