from __future__ import annotations

import os
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


class EventEnvelope(BaseModel):
    event_seq: int = Field(ge=1)
    event_type: str
    thread_id: str
    run_id: str
    trace_id: str
    timestamp: str
    payload: dict[str, Any] = Field(default_factory=dict)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class EventStream:
    def __init__(self) -> None:
        self._seq_map: dict[tuple[str, str], int] = defaultdict(int)
        self._events: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        self._window = int(os.getenv("EVENT_STREAM_WINDOW_SIZE", "300"))

    def publish(
        self,
        *,
        event_type: str,
        thread_id: str,
        run_id: str,
        trace_id: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        key = (thread_id, run_id)
        seq = self._seq_map[key] + 1
        self._seq_map[key] = seq
        envelope = EventEnvelope(
            event_seq=seq,
            event_type=event_type,
            thread_id=thread_id,
            run_id=run_id,
            trace_id=trace_id,
            timestamp=utc_now_iso(),
            payload=dict(payload or {}),
        )
        dumped = envelope.model_dump()
        window = self._events[key]
        window.append(dumped)
        if len(window) > self._window:
            del window[0 : len(window) - self._window]
        return dumped

    def load_since(self, *, thread_id: str, run_id: str, last_event_seq: int) -> list[dict[str, Any]]:
        key = (thread_id, run_id)
        return [item for item in self._events.get(key, []) if int(item.get("event_seq", 0)) > last_event_seq]

    def reset_for_tests(self) -> None:
        self._seq_map.clear()
        self._events.clear()


EVENT_STREAM = EventStream()
