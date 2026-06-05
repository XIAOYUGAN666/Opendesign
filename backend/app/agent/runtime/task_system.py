from __future__ import annotations

import json
import sqlite3
import time
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

TaskStatus = Literal["pending", "in_progress", "completed", "failed"]


@dataclass(frozen=True, slots=True)
class AgentTask:
    id: str
    subject: str
    description: str
    status: TaskStatus
    owner: str | None
    worktree: str | None
    blocked_by: list[str]
    created_at: str
    updated_at: str

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "subject": self.subject,
            "description": self.description,
            "status": self.status,
            "owner": self.owner,
            "worktree": self.worktree,
            "blocked_by": list(self.blocked_by),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass(frozen=True, slots=True)
class TaskOperationResult:
    ok: bool
    status: str
    task: AgentTask | None = None
    blocked_by: list[str] = field(default_factory=list)
    unblocked_task_ids: list[str] = field(default_factory=list)
    message: str = ""


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def _new_task_id() -> str:
    return f"task_{time.time_ns()}_{uuid.uuid4().hex[:8]}"


def _normalize_blocked_by(blocked_by: list[str] | None) -> list[str]:
    normalized: list[str] = []
    for value in blocked_by or []:
        task_id = str(value).strip()
        if task_id and task_id not in normalized:
            normalized.append(task_id)
    return normalized


class AgentTaskStore:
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
            CREATE TABLE IF NOT EXISTS agent_tasks (
              id TEXT PRIMARY KEY,
              subject TEXT NOT NULL,
              description TEXT NOT NULL,
              status TEXT NOT NULL,
              owner TEXT,
              worktree TEXT,
              blocked_by_json TEXT NOT NULL,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            )
            """
        )
        self._ensure_column(conn, "agent_tasks", "worktree", "TEXT")

    def _ensure_column(
        self,
        conn: sqlite3.Connection,
        table_name: str,
        column_name: str,
        column_definition: str,
    ) -> None:
        columns = {
            str(row["name"])
            for row in conn.execute(f"PRAGMA table_info({table_name})").fetchall()
        }
        if column_name not in columns:
            conn.execute(
                f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_definition}"
            )

    def create_task(
        self,
        *,
        subject: str,
        description: str = "",
        blocked_by: list[str] | None = None,
    ) -> AgentTask:
        clean_subject = subject.strip()
        if not clean_subject:
            msg = "Task subject must not be empty"
            raise ValueError(msg)

        now = _utc_now()
        task = AgentTask(
            id=_new_task_id(),
            subject=clean_subject,
            description=description.strip(),
            status="pending",
            owner=None,
            worktree=None,
            blocked_by=_normalize_blocked_by(blocked_by),
            created_at=now,
            updated_at=now,
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_tasks (
                  id, subject, description, status, owner, worktree, blocked_by_json,
                  created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task.id,
                    task.subject,
                    task.description,
                    task.status,
                    task.owner,
                    task.worktree,
                    json.dumps(task.blocked_by, ensure_ascii=False),
                    task.created_at,
                    task.updated_at,
                ),
            )
        return task

    def get_task(self, task_id: str) -> AgentTask:
        task = self._get_task(task_id)
        if task is None:
            raise KeyError(f"Task not found: {task_id}")
        return task

    def list_tasks(self) -> list[AgentTask]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM agent_tasks ORDER BY created_at ASC, id ASC"
            ).fetchall()
        return [self._row_to_task(row) for row in rows]

    def list_claimable_tasks(self) -> list[AgentTask]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM agent_tasks
                WHERE status = ? AND owner IS NULL
                ORDER BY created_at ASC, id ASC
                """,
                ("pending",),
            ).fetchall()
            tasks = [self._row_to_task(row) for row in rows]
            return [
                task
                for task in tasks
                if not self._blocking_dependencies_conn(conn, task)
            ]

    def can_start(self, task_id: str) -> bool:
        with self._connect() as conn:
            task = self._get_task_conn(conn, task_id)
            if task is None:
                return False
            return not self._blocking_dependencies_conn(conn, task)

    def claim_task(self, task_id: str, *, owner: str) -> TaskOperationResult:
        clean_owner = owner.strip()
        if not clean_owner:
            msg = "Task owner must not be empty"
            raise ValueError(msg)

        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            task = self._get_task_conn(conn, task_id)
            if task is None:
                return TaskOperationResult(
                    ok=False,
                    status="not_found",
                    message=f"Task not found: {task_id}",
                )
            if task.status != "pending":
                return TaskOperationResult(
                    ok=False,
                    status="unavailable",
                    task=task,
                    message=f"Task {task.id} is {task.status}, cannot claim",
                )
            if task.owner:
                return TaskOperationResult(
                    ok=False,
                    status="owned",
                    task=task,
                    message=f"Task {task.id} already owned by {task.owner}",
                )

            blocking = self._blocking_dependencies_conn(conn, task)
            if blocking:
                return TaskOperationResult(
                    ok=False,
                    status="blocked",
                    task=task,
                    blocked_by=blocking,
                    message=f"Blocked by: {', '.join(blocking)}",
                )

            now = _utc_now()
            conn.execute(
                """
                UPDATE agent_tasks
                SET status = ?, owner = ?, updated_at = ?
                WHERE id = ? AND status = ?
                """,
                ("in_progress", clean_owner, now, task.id, "pending"),
            )
            claimed = self._get_task_conn(conn, task.id)
        return TaskOperationResult(
            ok=True,
            status="claimed",
            task=claimed,
            message=f"Claimed {task.id} ({task.subject})",
        )

    def bind_worktree(self, task_id: str, *, worktree: str) -> TaskOperationResult:
        clean_worktree = str(worktree or "").strip()
        if not clean_worktree:
            msg = "Task worktree must not be empty"
            raise ValueError(msg)

        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            task = self._get_task_conn(conn, task_id)
            if task is None:
                return TaskOperationResult(
                    ok=False,
                    status="not_found",
                    message=f"Task not found: {task_id}",
                )
            now = _utc_now()
            conn.execute(
                """
                UPDATE agent_tasks
                SET worktree = ?, updated_at = ?
                WHERE id = ?
                """,
                (clean_worktree, now, task.id),
            )
            bound = self._get_task_conn(conn, task.id)
        return TaskOperationResult(
            ok=True,
            status="bound",
            task=bound,
            message=f"Bound {task.id} to worktree {clean_worktree}",
        )

    def complete_task(self, task_id: str) -> TaskOperationResult:
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            task = self._get_task_conn(conn, task_id)
            if task is None:
                return TaskOperationResult(
                    ok=False,
                    status="not_found",
                    message=f"Task not found: {task_id}",
                )
            if task.status != "in_progress":
                return TaskOperationResult(
                    ok=False,
                    status="invalid_status",
                    task=task,
                    message=f"Task {task.id} is {task.status}, cannot complete",
                )

            now = _utc_now()
            conn.execute(
                """
                UPDATE agent_tasks
                SET status = ?, updated_at = ?
                WHERE id = ?
                """,
                ("completed", now, task.id),
            )
            completed = self._get_task_conn(conn, task.id)
            pending_rows = conn.execute(
                "SELECT * FROM agent_tasks WHERE status = ? ORDER BY created_at ASC, id ASC",
                ("pending",),
            ).fetchall()
            unblocked = [
                self._row_to_task(row).id
                for row in pending_rows
                if self._row_to_task(row).blocked_by
                and not self._blocking_dependencies_conn(conn, self._row_to_task(row))
            ]
        return TaskOperationResult(
            ok=True,
            status="completed",
            task=completed,
            unblocked_task_ids=unblocked,
            message=f"Completed {task.id} ({task.subject})",
        )

    def fail_task(self, task_id: str, *, error: str = "") -> TaskOperationResult:
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            task = self._get_task_conn(conn, task_id)
            if task is None:
                return TaskOperationResult(
                    ok=False,
                    status="not_found",
                    message=f"Task not found: {task_id}",
                )
            if task.status != "in_progress":
                return TaskOperationResult(
                    ok=False,
                    status="invalid_status",
                    task=task,
                    message=f"Task {task.id} is {task.status}, cannot fail",
                )
            now = _utc_now()
            conn.execute(
                """
                UPDATE agent_tasks
                SET status = ?, updated_at = ?
                WHERE id = ?
                """,
                ("failed", now, task.id),
            )
            failed = self._get_task_conn(conn, task.id)
        detail = str(error or "").strip()
        message = f"Failed {task.id} ({task.subject})"
        if detail:
            message = f"{message}: {detail}"
        return TaskOperationResult(
            ok=True,
            status="failed",
            task=failed,
            message=message,
        )

    def _get_task(self, task_id: str) -> AgentTask | None:
        with self._connect() as conn:
            return self._get_task_conn(conn, task_id)

    def _get_task_conn(self, conn: sqlite3.Connection, task_id: str) -> AgentTask | None:
        row = conn.execute(
            "SELECT * FROM agent_tasks WHERE id = ?",
            (task_id,),
        ).fetchone()
        if row is None:
            return None
        return self._row_to_task(row)

    def _blocking_dependencies_conn(
        self,
        conn: sqlite3.Connection,
        task: AgentTask,
    ) -> list[str]:
        blocking: list[str] = []
        for dependency_id in task.blocked_by:
            dependency = self._get_task_conn(conn, dependency_id)
            if dependency is None or dependency.status != "completed":
                blocking.append(dependency_id)
        return blocking

    def _row_to_task(self, row: sqlite3.Row) -> AgentTask:
        raw_blocked_by = json.loads(row["blocked_by_json"])
        blocked_by = raw_blocked_by if isinstance(raw_blocked_by, list) else []
        return AgentTask(
            id=row["id"],
            subject=row["subject"],
            description=row["description"],
            status=row["status"],
            owner=row["owner"],
            worktree=row["worktree"],
            blocked_by=[str(value) for value in blocked_by],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
