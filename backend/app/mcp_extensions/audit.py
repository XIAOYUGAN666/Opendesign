from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SECRET_KEYS = {"api_key", "apikey", "authorization", "auth", "token", "secret", "password"}
SECRET_KEY_FRAGMENTS = {"apikey", "authorization", "auth", "token", "secret", "password"}
SECRET_ASSIGNMENT_RE = re.compile(
    r"(?i)\b(access[_-]?token|refresh[_-]?token|client[_-]?secret|api[_-]?key|"
    r"x-api-key|authorization|token|secret|password)(\s*[:=]\s*)([^\s,;&]+)"
)
BEARER_RE = re.compile(r"(?i)\bBearer\s+([A-Za-z0-9._~+/=-]+)")


def _is_secret_key(key: object) -> bool:
    lowered = str(key).lower()
    normalized = re.sub(r"[^a-z0-9]+", "", lowered)
    return lowered in SECRET_KEYS or any(
        fragment in normalized for fragment in SECRET_KEY_FRAGMENTS
    )


def _redact_string(value: str) -> str:
    value = SECRET_ASSIGNMENT_RE.sub(r"\1\2***", value)
    return BEARER_RE.sub("Bearer ***", value)


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: "***" if _is_secret_key(key) else _redact(entry)
            for key, entry in value.items()
        }
    if isinstance(value, list):
        return [_redact(entry) for entry in value]
    if isinstance(value, str):
        return _redact_string(value)
    return value


def summarize_value(value: Any, *, max_chars: int = 2000) -> str:
    text = json.dumps(_redact(value), ensure_ascii=False, default=str)
    if max_chars <= 0:
        return ""
    if len(text) <= max_chars:
        return text
    if max_chars <= 3:
        return text[:max_chars]
    return text[: max_chars - 3] + "..."


class McpAuditStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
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
                    status TEXT NOT NULL,
                    args_summary TEXT NOT NULL,
                    output_summary TEXT,
                    error TEXT,
                    approval_decision TEXT,
                    duration_ms INTEGER,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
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
        args: Any,
    ) -> None:
        timestamp = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO mcp_tool_audit
                    (call_id, thread_id, run_id, connector_id, tool_name, status,
                     args_summary, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    call_id,
                    thread_id,
                    run_id,
                    connector_id,
                    tool_name,
                    "started",
                    summarize_value(args),
                    timestamp,
                    timestamp,
                ),
            )

    def record_finished(self, *, call_id: str, output: Any, duration_ms: int) -> None:
        self._update(
            call_id=call_id,
            status="finished",
            output_summary=summarize_value(output),
            duration_ms=duration_ms,
        )

    def record_error(self, *, call_id: str, error: str, duration_ms: int) -> None:
        self._update(
            call_id=call_id,
            status="error",
            error=summarize_value(error),
            duration_ms=duration_ms,
        )

    def record_approval(self, *, call_id: str, decision: str) -> None:
        self._update(call_id=call_id, approval_decision=decision)

    def _update(self, *, call_id: str, **updates: Any) -> None:
        allowed = {
            "status",
            "output_summary",
            "error",
            "approval_decision",
            "duration_ms",
        }
        assignments = [f"{key} = ?" for key in updates if key in allowed]
        values = [updates[key] for key in updates if key in allowed]
        assignments.append("updated_at = ?")
        values.append(datetime.now(timezone.utc).isoformat())
        values.append(call_id)
        with self._connect() as connection:
            cursor = connection.execute(
                f"UPDATE mcp_tool_audit SET {', '.join(assignments)} WHERE call_id = ?",
                values,
            )
            if cursor.rowcount == 0:
                raise KeyError(call_id)

    def query(self, *, thread_id: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM mcp_tool_audit"
        params: list[Any] = []
        if thread_id:
            sql += " WHERE thread_id = ?"
            params.append(thread_id)
        sql += " ORDER BY created_at DESC"
        with self._connect() as connection:
            rows = connection.execute(sql, params).fetchall()
        return [dict(row) for row in rows]
