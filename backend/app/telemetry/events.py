from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_event(
    *,
    event_type: str,
    run_id: str,
    payload: dict[str, Any],
    trace_id: str | None = None,
    session_id: str | None = None,
    task_id: str | None = None,
    tenant_id: str | None = None,
    user_id: str | None = None,
) -> dict[str, Any]:
    event: dict[str, Any] = {
        "type": event_type,
        "run_id": run_id,
        "timestamp": utc_now_iso(),
        "payload": payload,
    }

    if trace_id:
        event["trace_id"] = trace_id
    if session_id:
        event["session_id"] = session_id
    if task_id:
        event["task_id"] = task_id
    if tenant_id:
        event["tenant_id"] = tenant_id
    if user_id:
        event["user_id"] = user_id

    return event
