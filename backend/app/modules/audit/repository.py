from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


class AuditLogRepository:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        self._setup(conn)
        return conn

    def _setup(self, conn: sqlite3.Connection) -> None:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tool_audit_logs (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              created_at TEXT NOT NULL,
              thread_id TEXT,
              run_id TEXT,
              server TEXT NOT NULL,
              tool_name TEXT NOT NULL,
              decision TEXT NOT NULL,
              args_json TEXT NOT NULL
            )
            """
        )
        columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(tool_audit_logs)").fetchall()
        }
        if "thread_id" not in columns:
            conn.execute("ALTER TABLE tool_audit_logs ADD COLUMN thread_id TEXT")
        if "run_id" not in columns:
            conn.execute("ALTER TABLE tool_audit_logs ADD COLUMN run_id TEXT")
        conn.commit()

    def list_tool_events(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM tool_audit_logs ORDER BY created_at DESC, id DESC LIMIT 100"
            ).fetchall()
        return [dict(row) for row in rows]

    def record_tool_event(
        self,
        *,
        server: str,
        tool_name: str,
        decision: str,
        args: dict[str, Any],
        thread_id: str | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        args_json = json.dumps(args, ensure_ascii=False, sort_keys=True, default=str)
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO tool_audit_logs (
                  created_at, thread_id, run_id, server, tool_name, decision, args_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (utc_now(), thread_id, run_id, server, tool_name, decision, args_json),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM tool_audit_logs WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
        return dict(row)
