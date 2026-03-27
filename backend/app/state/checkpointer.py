from __future__ import annotations

import os
import sqlite3
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver


_CHECKPOINTER: Any | None = None
_SQLITE_CONN: sqlite3.Connection | None = None


def _build_checkpointer() -> Any:
    global _SQLITE_CONN

    backend = os.getenv("CHECKPOINTER_BACKEND", "memory").strip().lower() or "memory"
    if backend == "sqlite":
        sqlite_path = os.getenv("CHECKPOINTER_SQLITE_PATH", "./opendesign-checkpoints.sqlite")
        _SQLITE_CONN = sqlite3.connect(sqlite_path, check_same_thread=False)
        return SqliteSaver(_SQLITE_CONN)
    return InMemorySaver()


def get_checkpointer() -> Any:
    global _CHECKPOINTER
    if _CHECKPOINTER is None:
        _CHECKPOINTER = _build_checkpointer()
    return _CHECKPOINTER


def reset_checkpointer_for_tests() -> None:
    global _CHECKPOINTER, _SQLITE_CONN
    if _SQLITE_CONN is not None:
        _SQLITE_CONN.close()
        _SQLITE_CONN = None
    _CHECKPOINTER = None
