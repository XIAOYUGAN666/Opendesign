from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_event(*, event_type: str, run_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": event_type,
        "run_id": run_id,
        "timestamp": utc_now_iso(),
        "payload": payload,
    }
