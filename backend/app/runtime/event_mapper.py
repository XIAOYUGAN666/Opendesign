from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


_STATUS_MAP = {
    "pending": "queued",
    "queued": "queued",
    "retrying": "running",
    "running": "running",
    "completed": "completed",
    "failed": "failed",
    "cancelled": "cancelled",
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def map_status_for_api(status: str) -> str:
    return _STATUS_MAP.get(status, status)


def _base_event(
    *,
    event_type: str,
    task_id: str,
    seq: int,
    trace_id: str,
    run_id: str,
    tenant_id: str,
    client_id: str,
    session_id: str,
    user_id: str,
) -> dict[str, Any]:
    return {
        "type": event_type,
        "task_id": task_id,
        "seq": seq,
        "trace_id": trace_id,
        "run_id": run_id,
        "tenant_id": tenant_id,
        "client_id": client_id,
        "session_id": session_id,
        "user_id": user_id,
        "ts": utc_now_iso(),
    }


def build_progress_event(
    *,
    task_id: str,
    seq: int,
    step_index: int,
    message: str,
    trace_id: str,
    run_id: str,
    tenant_id: str,
    client_id: str,
    session_id: str,
    user_id: str,
) -> dict[str, Any]:
    event = _base_event(
        event_type="progress",
        task_id=task_id,
        seq=seq,
        trace_id=trace_id,
        run_id=run_id,
        tenant_id=tenant_id,
        client_id=client_id,
        session_id=session_id,
        user_id=user_id,
    )
    event.update({"step_index": step_index, "status": "running", "message": message})
    return event


def build_result_event(
    *,
    task_id: str,
    seq: int,
    output: str,
    status: str = "completed",
    trace_id: str,
    run_id: str,
    tenant_id: str,
    client_id: str,
    session_id: str,
    user_id: str,
) -> dict[str, Any]:
    event = _base_event(
        event_type="result",
        task_id=task_id,
        seq=seq,
        trace_id=trace_id,
        run_id=run_id,
        tenant_id=tenant_id,
        client_id=client_id,
        session_id=session_id,
        user_id=user_id,
    )
    event.update({"status": status, "output": output})
    return event


def build_error_event(
    *,
    task_id: str,
    seq: int,
    code: str,
    message: str,
    trace_id: str,
    run_id: str,
    tenant_id: str,
    client_id: str,
    session_id: str,
    user_id: str,
) -> dict[str, Any]:
    event = _base_event(
        event_type="error",
        task_id=task_id,
        seq=seq,
        trace_id=trace_id,
        run_id=run_id,
        tenant_id=tenant_id,
        client_id=client_id,
        session_id=session_id,
        user_id=user_id,
    )
    event.update({"code": code, "message": message})
    return event


def build_cancel_ack_event(
    *,
    task_id: str,
    seq: int,
    message: str,
    trace_id: str,
    run_id: str,
    tenant_id: str,
    client_id: str,
    session_id: str,
    user_id: str,
) -> dict[str, Any]:
    event = _base_event(
        event_type="cancel_ack",
        task_id=task_id,
        seq=seq,
        trace_id=trace_id,
        run_id=run_id,
        tenant_id=tenant_id,
        client_id=client_id,
        session_id=session_id,
        user_id=user_id,
    )
    event.update({"status": "cancelled", "message": message})
    return event


def build_resume_ack_event(*, task_id: str, from_seq: int, to_seq: int) -> dict[str, Any]:
    return {
        "type": "resume_ack",
        "task_id": task_id,
        "from_seq": from_seq,
        "to_seq": to_seq,
        "ts": utc_now_iso(),
    }


def build_heartbeat_event(*, task_id: str, seq: int) -> dict[str, Any]:
    return {
        "type": "heartbeat",
        "task_id": task_id,
        "seq": seq,
        "ts": utc_now_iso(),
    }
