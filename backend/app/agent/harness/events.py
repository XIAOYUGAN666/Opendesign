from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal, TypedDict
from uuid import uuid4

HARNESS_EVENT_SCHEMA_VERSION = "2026-06-10.v1"
SECRET_KEYS = {"api_key", "apikey", "authorization", "password", "secret", "token"}
MAX_PREVIEW_CHARS = 512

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


def redact_mapping(value: dict[str, Any]) -> dict[str, Any]:
    redacted: dict[str, Any] = {}
    for key, item in value.items():
        key_text = str(key)
        if key_text.lower() in SECRET_KEYS:
            redacted[key_text] = "<redacted>"
        elif isinstance(item, dict):
            redacted[key_text] = redact_mapping(item)
        elif isinstance(item, list):
            redacted[key_text] = [
                redact_mapping(entry) if isinstance(entry, dict) else entry
                for entry in item
            ]
        else:
            redacted[key_text] = item
    return redacted


def summarize_value(value: Any) -> dict[str, Any]:
    if value is None:
        return {"type": "none", "size": 0, "truncated": False}
    text = repr(redact_mapping(value) if isinstance(value, dict) else value)
    truncated = len(text) > MAX_PREVIEW_CHARS
    return {
        "type": type(value).__name__,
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
            "input_summary": redact_mapping(input_summary or {}),
            "output_summary": redact_mapping(output_summary or {}),
            "error": redact_mapping(error) if error else None,
            "recovery": redact_mapping(recovery) if recovery else None,
            "state_diff": redact_mapping(state_diff) if state_diff else None,
            "metadata": {
                "kernel_mode": self._kernel_mode,
                **redact_mapping(metadata or {}),
            },
        }
        self._last_event_id = event_id
        return event
