from __future__ import annotations

import uuid


def new_trace_id() -> str:
    return uuid.uuid4().hex


def new_run_id() -> str:
    return uuid.uuid4().hex
