from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


class McpAuditStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.db_path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 5000")
        connection.execute("PRAGMA journal_mode = WAL")
        return connection

    def _ensure_schema(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS mcp_tool_audit (
                    call_id TEXT PRIMARY KEY,
                    thread_id TEXT,
                    run_id TEXT,
                    connector_id TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    canonical_name TEXT NOT NULL,
                    profile TEXT,
                    risk_level TEXT NOT NULL,
                    args_json TEXT NOT NULL,
                    approval_status TEXT NOT NULL,
                    status TEXT NOT NULL,
                    output_json TEXT,
                    error TEXT,
                    duration_ms INTEGER,
                    started_at TEXT NOT NULL,
                    finished_at TEXT
                )
                """
            )

    def record_started(
        self,
        *,
        thread_id: str | None,
        run_id: str | None,
        call_id: str,
        connector_id: str,
        tool_name: str,
        canonical_name: str,
        profile: str | None,
        risk_level: str,
        args: Any,
        approval_status: str,
    ) -> None:
        timestamp = _utc_now()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO mcp_tool_audit
                    (call_id, thread_id, run_id, connector_id, tool_name,
                     canonical_name, profile, risk_level, args_json,
                     approval_status, status, output_json, error, duration_ms,
                     started_at, finished_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    call_id,
                    thread_id,
                    run_id,
                    connector_id,
                    tool_name,
                    canonical_name,
                    profile,
                    risk_level,
                    _json_dumps(args),
                    approval_status,
                    "started",
                    None,
                    None,
                    None,
                    timestamp,
                    None,
                ),
            )

    def record_finished(self, call_id: str, output: Any, duration_ms: int) -> None:
        self._update(
            call_id,
            status="finished",
            output_json=_json_dumps(output),
            error=None,
            duration_ms=duration_ms,
            finished_at=_utc_now(),
        )

    def record_error(self, call_id: str, error: str, duration_ms: int) -> None:
        self._update(
            call_id,
            status="error",
            output_json=None,
            error=str(error),
            duration_ms=duration_ms,
            finished_at=_utc_now(),
        )

    def _update(self, call_id: str, **updates: Any) -> None:
        allowed = {"status", "output_json", "error", "duration_ms", "finished_at"}
        assignments = [f"{key} = ?" for key in updates if key in allowed]
        values = [updates[key] for key in updates if key in allowed]
        values.append(call_id)
        with self._connect() as connection:
            cursor = connection.execute(
                f"UPDATE mcp_tool_audit SET {', '.join(assignments)} WHERE call_id = ?",
                values,
            )
            if cursor.rowcount == 0:
                raise KeyError(call_id)

    def query(self, thread_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        sql = "SELECT * FROM mcp_tool_audit"
        params: list[Any] = []
        if thread_id is not None:
            sql += " WHERE thread_id = ?"
            params.append(thread_id)
        sql += " ORDER BY COALESCE(finished_at, started_at) DESC, rowid DESC LIMIT ?"
        params.append(max(0, int(limit)))
        with self._connect() as connection:
            rows = connection.execute(sql, params).fetchall()
        return [dict(row) for row in rows]
