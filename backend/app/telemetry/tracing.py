from __future__ import annotations

import uuid


def build_trace_context(*, tenant_id: str, client_id: str, task_id: str, trace_id: str, run_id: str) -> dict[str, str]:
    return {
        "tenant_id": tenant_id,
        "client_id": client_id,
        "task_id": task_id,
        "trace_id": trace_id,
        "run_id": run_id,
    }


def new_trace_id() -> str:
    return uuid.uuid4().hex


def new_run_id() -> str:
    return uuid.uuid4().hex
