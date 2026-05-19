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

    def publish_step_progress(
        self,
        *,
        thread_id: str,
        run_id: str,
        trace_id: str,
        step_id: str,
        step_type: str,
        status: str,
        input_summary: str = "",
        output_summary: str = "",
    ) -> dict[str, Any]:
        payload = {
            "step_id": step_id,
            "step_type": step_type,
            "status": status,
        }
        if input_summary:
            payload["input_summary"] = input_summary
        if output_summary:
            payload["output_summary"] = output_summary
        return self.publish(
            event_type="step.progress",
            thread_id=thread_id,
            run_id=run_id,
            trace_id=trace_id,
            payload=payload,
        )

    def publish_tool_call_started(
        self,
        *,
        thread_id: str,
        run_id: str,
        trace_id: str,
        tool_call_id: str,
        step_id: str,
        tool_name: str,
        tool_source: str,
        input_digest: str,
    ) -> dict[str, Any]:
        return self.publish(
            event_type="tool_call.started",
            thread_id=thread_id,
            run_id=run_id,
            trace_id=trace_id,
            payload={
                "tool_call_id": tool_call_id,
                "step_id": step_id,
                "tool_name": tool_name,
                "tool_source": tool_source,
                "input_digest": input_digest,
            },
        )

    def publish_tool_call_completed(
        self,
        *,
        thread_id: str,
        run_id: str,
        trace_id: str,
        tool_call_id: str,
        duration_ms: int,
        output_digest: str,
        status: str = "success",
    ) -> dict[str, Any]:
        return self.publish(
            event_type="tool_call.completed",
            thread_id=thread_id,
            run_id=run_id,
            trace_id=trace_id,
            payload={
                "tool_call_id": tool_call_id,
                "status": status,
                "duration_ms": max(0, duration_ms),
                "output_digest": output_digest,
            },
        )

    def publish_tool_call_failed(
        self,
        *,
        thread_id: str,
        run_id: str,
        trace_id: str,
        tool_call_id: str,
        error_code: str,
        message: str,
        status: str = "error",
    ) -> dict[str, Any]:
        return self.publish(
            event_type="tool_call.failed",
            thread_id=thread_id,
            run_id=run_id,
            trace_id=trace_id,
            payload={
                "tool_call_id": tool_call_id,
                "status": status,
                "error_code": error_code,
                "message": message,
            },
        )

    def load_since(
        self,
        *,
        thread_id: str,
        run_id: str,
        last_event_seq: int,
    ) -> list[dict[str, Any]]:
        key = (thread_id, run_id)
        terminal_event_types = {"final.answer", "task.failed", "error", "cancel_ack"}
        items = [
            item
            for item in self._events.get(key, [])
            if int(item.get("event_seq", 0)) > last_event_seq
        ]
        deduped: list[dict[str, Any]] = []
        terminal_seen = False
        for item in items:
            event_type = str(item.get("event_type", ""))
            if event_type in terminal_event_types:
                if terminal_seen:
                    continue
                terminal_seen = True
            deduped.append(item)
        return deduped

    def latest_run_id_for_thread(self, *, thread_id: str) -> str | None:
        run_ids = [run for current_thread, run in self._events if current_thread == thread_id]
        if not run_ids:
            return None
        return run_ids[-1]

    def reset_for_tests(self) -> None:
        self._seq_map.clear()
        self._events.clear()


EVENT_STREAM = EventStream()
