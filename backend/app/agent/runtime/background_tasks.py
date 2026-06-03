from __future__ import annotations

import sqlite3
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from html import escape
from pathlib import Path
from typing import Any

from langchain_core.messages import ToolMessage
from langgraph.prebuilt.tool_node import ToolCallRequest

AsyncToolExecutor = Callable[[ToolCallRequest], Any]
BACKGROUND_CONTROL_ARG = "run_in_background"
BACKGROUND_ENABLED_TOOLS = {"task"}

@dataclass(frozen=True, slots=True)
class BackgroundTask:
    id: str
    tool_name: str
    tool_call_id: str
    summary: str
    status: str
    thread_id: str | None
    run_id: str | None
    created_at: str
    updated_at: str
    completed_at: str | None
    notified_at: str | None
    output: str
    error: str

    def to_dict(self) -> dict[str, str | None]:
        return {
            "id": self.id,
            "tool_name": self.tool_name,
            "tool_call_id": self.tool_call_id,
            "summary": self.summary,
            "status": self.status,
            "thread_id": self.thread_id,
            "run_id": self.run_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "completed_at": self.completed_at,
            "notified_at": self.notified_at,
            "output": self.output,
            "error": self.error,
        }


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def _new_task_id() -> str:
    return f"bg_{time.time_ns()}_{uuid.uuid4().hex[:8]}"


class BackgroundTaskStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path, timeout=30.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        self._setup(conn)
        return conn

    def _setup(self, conn: sqlite3.Connection) -> None:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS background_tasks (
              id TEXT PRIMARY KEY,
              tool_name TEXT NOT NULL,
              tool_call_id TEXT NOT NULL,
              summary TEXT NOT NULL,
              status TEXT NOT NULL,
              thread_id TEXT,
              run_id TEXT,
              output TEXT NOT NULL,
              error TEXT NOT NULL,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              completed_at TEXT,
              notified_at TEXT
            )
            """
        )

    def create_task(
        self,
        *,
        tool_name: str,
        tool_call_id: str,
        summary: str,
        thread_id: str | None = None,
        run_id: str | None = None,
    ) -> BackgroundTask:
        now = _utc_now()
        task = BackgroundTask(
            id=_new_task_id(),
            tool_name=tool_name,
            tool_call_id=tool_call_id,
            summary=summary.strip(),
            status="running",
            thread_id=thread_id,
            run_id=run_id,
            created_at=now,
            updated_at=now,
            completed_at=None,
            notified_at=None,
            output="",
            error="",
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO background_tasks (
                  id, tool_name, tool_call_id, summary, status, thread_id,
                  run_id, output, error, created_at, updated_at, completed_at,
                  notified_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task.id,
                    task.tool_name,
                    task.tool_call_id,
                    task.summary,
                    task.status,
                    task.thread_id,
                    task.run_id,
                    task.output,
                    task.error,
                    task.created_at,
                    task.updated_at,
                    task.completed_at,
                    task.notified_at,
                ),
            )
        return task

    def complete_task(self, task_id: str, *, output: str) -> BackgroundTask:
        return self._finish_task(task_id, status="completed", output=output, error="")

    def fail_task(self, task_id: str, *, error: str) -> BackgroundTask:
        return self._finish_task(task_id, status="failed", output="", error=error)

    def list_tasks(self, *, thread_id: str | None = None) -> list[BackgroundTask]:
        with self._connect() as conn:
            if thread_id is None:
                rows = conn.execute(
                    "SELECT * FROM background_tasks ORDER BY created_at ASC, id ASC"
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM background_tasks
                    WHERE thread_id = ?
                    ORDER BY created_at ASC, id ASC
                    """,
                    (thread_id,),
                ).fetchall()
        return [self._row_to_task(row) for row in rows]

    def collect_completed_notifications(self, *, thread_id: str | None = None) -> list[str]:
        now = _utc_now()
        with self._connect() as conn:
            if thread_id is None:
                rows = conn.execute(
                    """
                    SELECT * FROM background_tasks
                    WHERE status IN ('completed', 'failed') AND notified_at IS NULL
                    ORDER BY updated_at ASC, id ASC
                    """
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM background_tasks
                    WHERE thread_id = ?
                      AND status IN ('completed', 'failed')
                      AND notified_at IS NULL
                    ORDER BY updated_at ASC, id ASC
                    """,
                    (thread_id,),
                ).fetchall()
            task_ids = [row["id"] for row in rows]
            if task_ids:
                placeholders = ", ".join("?" for _ in task_ids)
                conn.execute(
                    f"UPDATE background_tasks SET notified_at = ? WHERE id IN ({placeholders})",
                    (now, *task_ids),
                )
        return [self._format_notification(self._row_to_task(row)) for row in rows]

    def _finish_task(
        self,
        task_id: str,
        *,
        status: str,
        output: str,
        error: str,
    ) -> BackgroundTask:
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE background_tasks
                SET status = ?, output = ?, error = ?, updated_at = ?, completed_at = ?
                WHERE id = ?
                """,
                (status, output, error, now, now, task_id),
            )
            row = conn.execute(
                "SELECT * FROM background_tasks WHERE id = ?",
                (task_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"Background task not found: {task_id}")
        return self._row_to_task(row)

    def _row_to_task(self, row: sqlite3.Row) -> BackgroundTask:
        return BackgroundTask(
            id=row["id"],
            tool_name=row["tool_name"],
            tool_call_id=row["tool_call_id"],
            summary=row["summary"],
            status=row["status"],
            thread_id=row["thread_id"],
            run_id=row["run_id"],
            output=row["output"],
            error=row["error"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            completed_at=row["completed_at"],
            notified_at=row["notified_at"],
        )

    def _format_notification(self, task: BackgroundTask) -> str:
        summary = task.error if task.status == "failed" else task.output
        preview = summary[:1000]
        return (
            "<task_notification>\n"
            f"  <task_id>{escape(task.id)}</task_id>\n"
            f"  <status>{escape(task.status)}</status>\n"
            f"  <tool_name>{escape(task.tool_name)}</tool_name>\n"
            f"  <summary>{escape(preview)}</summary>\n"
            "</task_notification>"
        )


class BackgroundTaskManager:
    def __init__(self, store: BackgroundTaskStore) -> None:
        self.store = store

    def should_run_background(self, tool_name: str, args: dict[str, Any]) -> bool:
        return (
            tool_name in BACKGROUND_ENABLED_TOOLS
            and self._is_background_requested(args.get(BACKGROUND_CONTROL_ARG))
        )

    async def astart(
        self,
        request: ToolCallRequest,
        execute: AsyncToolExecutor,
    ) -> ToolMessage:
        tool_call = request.tool_call
        tool_name = str(tool_call.get("name", "") or "")
        tool_call_id = str(tool_call.get("id", "") or "")
        args = dict(tool_call.get("args") or {})
        summary = self._summary_for_args(tool_name, args)
        context = self._extract_context(getattr(request.runtime, "config", None))
        task = self.store.create_task(
            tool_name=tool_name,
            tool_call_id=tool_call_id,
            summary=summary,
            thread_id=context["thread_id"],
            run_id=context["run_id"],
        )
        background_request = self._without_background_arg(request)

        async def worker() -> None:
            try:
                output = await self._maybe_await(execute(background_request))
                self.store.complete_task(task.id, output=self._output_text(output))
            except Exception as exc:  # noqa: BLE001 - preserve background diagnostics.
                self.store.fail_task(task.id, error=f"{type(exc).__name__}: {exc}")

        import asyncio

        asyncio.create_task(worker())
        return ToolMessage(
            content=(
                f"[Background task {task.id} started] "
                f"{summary}. Result will be available when complete."
            ),
            name=tool_name,
            tool_call_id=tool_call_id,
        )

    def snapshot(self, *, thread_id: str | None = None) -> list[dict[str, Any]]:
        return [task.to_dict() for task in self.store.list_tasks(thread_id=thread_id)]

    def collect_notifications(self, *, thread_id: str | None = None) -> list[str]:
        return self.store.collect_completed_notifications(thread_id=thread_id)

    def _without_background_arg(self, request: ToolCallRequest) -> ToolCallRequest:
        args = dict(request.tool_call.get("args") or {})
        args.pop(BACKGROUND_CONTROL_ARG, None)
        tool_call = dict(request.tool_call)
        tool_call["args"] = args
        return request.override(tool_call=tool_call)

    def _summary_for_args(self, tool_name: str, args: dict[str, Any]) -> str:
        for key in ("description", "command", "query", "subject"):
            value = args.get(key)
            if value is not None and str(value).strip():
                return str(value).strip()[:240]
        return tool_name

    def _extract_context(self, config: Any) -> dict[str, str | None]:
        if not isinstance(config, dict):
            return {"thread_id": None, "run_id": None}
        configurable = config.get("configurable") or {}
        metadata = config.get("metadata") or {}
        return {
            "thread_id": self._string_or_none(
                configurable.get("thread_id") or metadata.get("thread_id")
            ),
            "run_id": self._string_or_none(
                metadata.get("run_id")
                or configurable.get("run_id")
                or config.get("run_id")
            ),
        }

    def _output_text(self, output: Any) -> str:
        if isinstance(output, ToolMessage):
            return self._content_text(output.content)
        return self._content_text(output)

    def _content_text(self, value: Any) -> str:
        if isinstance(value, str):
            return value
        if isinstance(value, list):
            return "\n".join(self._content_text(item) for item in value if item is not None)
        return str(value or "")

    async def _maybe_await(self, value: Any) -> Any:
        import inspect

        if inspect.isawaitable(value):
            return await value
        return value

    def _string_or_none(self, value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    def _is_background_requested(self, value: Any) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "on"}
        if isinstance(value, int):
            return value == 1
        return False
