from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver


_CHECKPOINTER: Any | None = None
_SQLITE_CONN: sqlite3.Connection | None = None


class ThreadCheckpointStore:
    """Thread 维度的 checkpoint 持久化仓储接口。"""

    def __init__(self) -> None:
        self._backend = os.getenv("THREAD_CHECKPOINT_BACKEND", "memory").strip().lower() or "memory"
        self._sqlite_path = os.getenv("THREAD_CHECKPOINT_SQLITE_PATH", "./opendesign-thread-checkpoints.sqlite")
        self._memory: dict[str, list[dict[str, Any]]] = {}

    def save(
        self,
        *,
        thread_id: str,
        checkpoint_id: str,
        run_id: str,
        payload: dict[str, Any],
    ) -> None:
        record = {
            "thread_id": thread_id,
            "checkpoint_id": checkpoint_id,
            "run_id": run_id,
            "payload": dict(payload),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        if self._backend == "sqlite":
            self._save_sqlite(record)
            return
        bucket = self._memory.setdefault(thread_id, [])
        bucket.append(record)

    def load_latest(self, *, thread_id: str) -> dict[str, Any] | None:
        if self._backend == "sqlite":
            return self._load_latest_sqlite(thread_id=thread_id)
        bucket = self._memory.get(thread_id, [])
        if not bucket:
            return None
        return dict(bucket[-1])

    def list_by_thread(self, *, thread_id: str, limit: int = 20) -> list[dict[str, Any]]:
        if self._backend == "sqlite":
            return self._list_sqlite(thread_id=thread_id, limit=limit)
        bucket = self._memory.get(thread_id, [])
        start = max(0, len(bucket) - max(1, limit))
        return [dict(item) for item in bucket[start:]]

    def reset_for_tests(self) -> None:
        self._memory.clear()

    def _ensure_sqlite_schema(self) -> None:
        with sqlite3.connect(self._sqlite_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS thread_checkpoints (
                    thread_id TEXT NOT NULL,
                    checkpoint_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (thread_id, checkpoint_id)
                )
                """
            )
            conn.commit()

    def _save_sqlite(self, record: dict[str, Any]) -> None:
        self._ensure_sqlite_schema()
        with sqlite3.connect(self._sqlite_path) as conn:
            conn.execute(
                """
                INSERT INTO thread_checkpoints(thread_id, checkpoint_id, run_id, payload_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(thread_id, checkpoint_id)
                DO UPDATE SET run_id=excluded.run_id, payload_json=excluded.payload_json, created_at=excluded.created_at
                """,
                (
                    record["thread_id"],
                    record["checkpoint_id"],
                    record["run_id"],
                    json.dumps(record["payload"], ensure_ascii=False),
                    record["created_at"],
                ),
            )
            conn.commit()

    def _load_latest_sqlite(self, *, thread_id: str) -> dict[str, Any] | None:
        self._ensure_sqlite_schema()
        with sqlite3.connect(self._sqlite_path) as conn:
            row = conn.execute(
                """
                SELECT thread_id, checkpoint_id, run_id, payload_json, created_at
                FROM thread_checkpoints
                WHERE thread_id = ?
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (thread_id,),
            ).fetchone()
        if row is None:
            return None
        payload: dict[str, Any]
        try:
            raw = json.loads(row[3])
            payload = raw if isinstance(raw, dict) else {}
        except json.JSONDecodeError:
            payload = {}
        return {
            "thread_id": row[0],
            "checkpoint_id": row[1],
            "run_id": row[2],
            "payload": payload,
            "created_at": row[4],
        }

    def _list_sqlite(self, *, thread_id: str, limit: int) -> list[dict[str, Any]]:
        self._ensure_sqlite_schema()
        rows: list[tuple[Any, ...]]
        with sqlite3.connect(self._sqlite_path) as conn:
            rows = conn.execute(
                """
                SELECT thread_id, checkpoint_id, run_id, payload_json, created_at
                FROM thread_checkpoints
                WHERE thread_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (thread_id, max(1, limit)),
            ).fetchall()
        result: list[dict[str, Any]] = []
        for row in rows:
            try:
                raw = json.loads(row[3])
                payload = raw if isinstance(raw, dict) else {}
            except json.JSONDecodeError:
                payload = {}
            result.append(
                {
                    "thread_id": row[0],
                    "checkpoint_id": row[1],
                    "run_id": row[2],
                    "payload": payload,
                    "created_at": row[4],
                }
            )
        result.reverse()
        return result


def _build_checkpointer() -> Any:
    global _SQLITE_CONN

    # 默认 memory；生产/联调可切换 sqlite 保留图执行快照。
    backend = os.getenv("CHECKPOINTER_BACKEND", "memory").strip().lower() or "memory"
    if backend == "sqlite":
        sqlite_path = os.getenv("CHECKPOINTER_SQLITE_PATH", "./opendesign-checkpoints.sqlite")
        _SQLITE_CONN = sqlite3.connect(sqlite_path, check_same_thread=False)
        return SqliteSaver(_SQLITE_CONN)
    return InMemorySaver()


def get_checkpointer() -> Any:
    """懒加载单例，避免每次请求重复创建后端资源。"""
    global _CHECKPOINTER
    if _CHECKPOINTER is None:
        _CHECKPOINTER = _build_checkpointer()
    return _CHECKPOINTER


def reset_checkpointer_for_tests() -> None:
    """测试辅助：释放 sqlite 连接并重置单例。"""
    global _CHECKPOINTER, _SQLITE_CONN
    if _SQLITE_CONN is not None:
        _SQLITE_CONN.close()
        _SQLITE_CONN = None
    _CHECKPOINTER = None


THREAD_CHECKPOINT_STORE = ThreadCheckpointStore()
