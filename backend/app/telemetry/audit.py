from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any


class AuditLogger:
    def __init__(self) -> None:
        self._backend = os.getenv("AUDIT_BACKEND", "memory").strip().lower() or "memory"
        self._sqlite_path = os.getenv("AUDIT_SQLITE_PATH", "./opendesign-audit.sqlite")
        self._events: list[dict[str, Any]] = []

    def write(
        self,
        *,
        actor_id: str,
        actor_role: str,
        action: str,
        target_type: str,
        target_id: str,
        result: str,
        trace_id: str | None = None,
        run_id: str | None = None,
        thread_id: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        event = {
            "audit_id": f"audit_{uuid.uuid4().hex[:12]}",
            "actor_id": actor_id,
            "actor_role": actor_role,
            "action": action,
            "target_type": target_type,
            "target_id": target_id,
            "result": result,
            "trace_id": trace_id,
            "run_id": run_id,
            "thread_id": thread_id,
            "details": dict(details or {}),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        if self._backend == "sqlite":
            self._save_sqlite(event)
        else:
            self._events.append(event)
        return dict(event)

    def query(
        self,
        *,
        actor_id: str | None = None,
        target_type: str | None = None,
        trace_id: str | None = None,
        run_id: str | None = None,
        thread_id: str | None = None,
        action: str | None = None,
        result: str | None = None,
        tool_name: str | None = None,
        start_at: str | None = None,
        end_at: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        if self._backend == "sqlite":
            return self._query_sqlite(
                actor_id=actor_id,
                target_type=target_type,
                trace_id=trace_id,
                run_id=run_id,
                thread_id=thread_id,
                action=action,
                result=result,
                tool_name=tool_name,
                start_at=start_at,
                end_at=end_at,
                limit=limit,
            )

        rows = list(self._events)
        if actor_id:
            rows = [item for item in rows if item.get("actor_id") == actor_id]
        if target_type:
            rows = [item for item in rows if item.get("target_type") == target_type]
        if trace_id:
            rows = [item for item in rows if item.get("trace_id") == trace_id]
        if run_id:
            rows = [item for item in rows if item.get("run_id") == run_id]
        if thread_id:
            rows = [item for item in rows if item.get("thread_id") == thread_id]
        if action:
            rows = [item for item in rows if item.get("action") == action]
        if result:
            rows = [item for item in rows if item.get("result") == result]
        if tool_name:
            rows = [item for item in rows if str(item.get("details", {}).get("tool_name", "")) == tool_name]
        if start_at:
            rows = [item for item in rows if str(item.get("created_at", "")) >= start_at]
        if end_at:
            rows = [item for item in rows if str(item.get("created_at", "")) <= end_at]
        return [dict(item) for item in rows[-max(1, limit) :]]

    def reset_for_tests(self) -> None:
        self._events.clear()

    def _ensure_sqlite_schema(self) -> None:
        with sqlite3.connect(self._sqlite_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_logs (
                    audit_id TEXT PRIMARY KEY,
                    actor_id TEXT NOT NULL,
                    actor_role TEXT NOT NULL,
                    action TEXT NOT NULL,
                    target_type TEXT NOT NULL,
                    target_id TEXT NOT NULL,
                    result TEXT NOT NULL,
                    trace_id TEXT,
                    run_id TEXT,
                    thread_id TEXT,
                    details_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_trace_id ON audit_logs(trace_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_run_id ON audit_logs(run_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_thread_id ON audit_logs(thread_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_created_at ON audit_logs(created_at)")
            conn.commit()

    def _save_sqlite(self, event: dict[str, Any]) -> None:
        self._ensure_sqlite_schema()
        with sqlite3.connect(self._sqlite_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO audit_logs(
                    audit_id, actor_id, actor_role, action, target_type, target_id,
                    result, trace_id, run_id, thread_id, details_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event["audit_id"],
                    event["actor_id"],
                    event["actor_role"],
                    event["action"],
                    event["target_type"],
                    event["target_id"],
                    event["result"],
                    event["trace_id"],
                    event["run_id"],
                    event["thread_id"],
                    json.dumps(event["details"], ensure_ascii=False),
                    event["created_at"],
                ),
            )
            conn.commit()

    def _query_sqlite(
        self,
        *,
        actor_id: str | None,
        target_type: str | None,
        trace_id: str | None,
        run_id: str | None,
        thread_id: str | None,
        action: str | None,
        result: str | None,
        tool_name: str | None,
        start_at: str | None,
        end_at: str | None,
        limit: int,
    ) -> list[dict[str, Any]]:
        self._ensure_sqlite_schema()
        clauses: list[str] = []
        params: list[Any] = []
        if actor_id:
            clauses.append("actor_id = ?")
            params.append(actor_id)
        if target_type:
            clauses.append("target_type = ?")
            params.append(target_type)
        if trace_id:
            clauses.append("trace_id = ?")
            params.append(trace_id)
        if run_id:
            clauses.append("run_id = ?")
            params.append(run_id)
        if thread_id:
            clauses.append("thread_id = ?")
            params.append(thread_id)
        if action:
            clauses.append("action = ?")
            params.append(action)
        if result:
            clauses.append("result = ?")
            params.append(result)
        if tool_name:
            clauses.append("details_json LIKE ?")
            params.append(f'%"tool_name": "{tool_name}"%')
        if start_at:
            clauses.append("created_at >= ?")
            params.append(start_at)
        if end_at:
            clauses.append("created_at <= ?")
            params.append(end_at)

        where_clause = ""
        if clauses:
            where_clause = "WHERE " + " AND ".join(clauses)

        sql = (
            "SELECT audit_id, actor_id, actor_role, action, target_type, target_id, result, "
            "trace_id, run_id, thread_id, details_json, created_at "
            "FROM audit_logs "
            f"{where_clause} "
            "ORDER BY created_at DESC LIMIT ?"
        )
        params.append(max(1, limit))

        with sqlite3.connect(self._sqlite_path) as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()

        result: list[dict[str, Any]] = []
        for row in rows:
            try:
                details = json.loads(row[10])
                details = details if isinstance(details, dict) else {}
            except json.JSONDecodeError:
                details = {}
            result.append(
                {
                    "audit_id": row[0],
                    "actor_id": row[1],
                    "actor_role": row[2],
                    "action": row[3],
                    "target_type": row[4],
                    "target_id": row[5],
                    "result": row[6],
                    "trace_id": row[7],
                    "run_id": row[8],
                    "thread_id": row[9],
                    "details": details,
                    "created_at": row[11],
                }
            )
        result.reverse()
        return result


AUDIT_LOGGER = AuditLogger()
