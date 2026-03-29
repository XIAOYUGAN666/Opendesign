from __future__ import annotations

import json
import os
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import aiosqlite


@dataclass(slots=True)
class TaskRecord:
    task_id: str
    tenant_id: str
    client_id: str
    user_id: str
    session_id: str
    input_prompt: str
    status: str
    current_step_index: int
    retry_count: int
    max_retries: int
    trace_id: str
    run_id: str
    last_updated: str
    error: dict[str, Any] | None


class TaskRepository:
    def __init__(self) -> None:
        backend_dir = Path(__file__).resolve().parents[2]
        default_sqlite_path = str((backend_dir / "opendesign-runtime-state.sqlite").resolve())
        self._path = os.getenv("TASK_STATE_SQLITE_PATH", default_sqlite_path)

    async def ensure_schema(self) -> None:
        async with aiosqlite.connect(self._path) as conn:
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_tasks (
                    task_id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    client_id TEXT NOT NULL,
                    user_id TEXT NOT NULL DEFAULT '',
                    session_id TEXT NOT NULL DEFAULT '',
                    input_prompt TEXT NOT NULL,
                    status TEXT NOT NULL,
                    current_step_index INTEGER NOT NULL DEFAULT 0,
                    retry_count INTEGER NOT NULL DEFAULT 0,
                    max_retries INTEGER NOT NULL DEFAULT 3,
                    trace_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    error_json TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    retry_in_progress INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            await self._ensure_task_columns(conn)
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_steps (
                    step_id TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL,
                    tenant_id TEXT NOT NULL,
                    idx INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    payload_json TEXT,
                    updated_at TEXT NOT NULL,
                    UNIQUE(task_id, idx)
                )
                """
            )
            await conn.commit()

    async def _ensure_task_columns(self, conn: aiosqlite.Connection) -> None:
        cursor = await conn.execute("PRAGMA table_info(agent_tasks)")
        rows = await cursor.fetchall()
        existing = {str(row[1]) for row in rows}
        if "user_id" not in existing:
            await conn.execute("ALTER TABLE agent_tasks ADD COLUMN user_id TEXT NOT NULL DEFAULT ''")
        if "session_id" not in existing:
            await conn.execute("ALTER TABLE agent_tasks ADD COLUMN session_id TEXT NOT NULL DEFAULT ''")

    async def create_task(
        self,
        *,
        task_id: str,
        tenant_id: str,
        client_id: str,
        user_id: str,
        session_id: str,
        input_prompt: str,
        status: str,
        trace_id: str,
        run_id: str,
    ) -> None:
        await self.ensure_schema()
        now = datetime.now(timezone.utc).isoformat()
        async with aiosqlite.connect(self._path) as conn:
            await conn.execute(
                """
                INSERT INTO agent_tasks(
                    task_id, tenant_id, client_id, user_id, session_id, input_prompt, status,
                    current_step_index, retry_count, max_retries,
                    trace_id, run_id, error_json, created_at, updated_at, retry_in_progress
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0, 3, ?, ?, NULL, ?, ?, 0)
                """,
                (task_id, tenant_id, client_id, user_id, session_id, input_prompt, status, trace_id, run_id, now, now),
            )
            await conn.commit()

    async def get_task(self, task_id: str) -> TaskRecord | None:
        await self.ensure_schema()
        async with aiosqlite.connect(self._path) as conn:
            cursor = await conn.execute(
                """
                SELECT task_id, tenant_id, client_id, status, current_step_index,
                        retry_count, max_retries, trace_id, run_id, updated_at, error_json, input_prompt,
                        user_id, session_id
                FROM agent_tasks WHERE task_id = ?
                """,
                (task_id,),
            )
            row = await cursor.fetchone()
        if not row:
            return None
        error = json.loads(row[10]) if row[10] else None
        return TaskRecord(
            task_id=row[0],
            tenant_id=row[1],
            client_id=row[2],
            input_prompt=row[11],
            status=row[3],
            current_step_index=row[4],
            retry_count=row[5],
            max_retries=row[6],
            trace_id=row[7],
            run_id=row[8],
            last_updated=row[9],
            error=error if isinstance(error, dict) else None,
            user_id=row[12] or "",
            session_id=row[13] or "",
        )

    async def update_task_status(
        self,
        *,
        task_id: str,
        status: str,
        current_step_index: int | None = None,
        error: dict[str, Any] | None = None,
    ) -> None:
        await self.ensure_schema()
        now = datetime.now(timezone.utc).isoformat()
        fields: list[str] = ["status = ?", "updated_at = ?"]
        params: list[Any] = [status, now]
        if current_step_index is not None:
            fields.append("current_step_index = ?")
            params.append(current_step_index)
        if error is not None:
            fields.append("error_json = ?")
            params.append(json.dumps(error, ensure_ascii=False))
        params.append(task_id)
        async with aiosqlite.connect(self._path) as conn:
            await conn.execute(
                f"UPDATE agent_tasks SET {', '.join(fields)} WHERE task_id = ?",
                tuple(params),
            )
            await conn.commit()

    async def start_retry(self, task_id: str) -> bool:
        """返回 False 表示已有 retry 进行中。"""
        await self.ensure_schema()
        async with aiosqlite.connect(self._path) as conn:
            await conn.execute("BEGIN IMMEDIATE")
            cursor = await conn.execute(
                "SELECT retry_in_progress, retry_count, max_retries FROM agent_tasks WHERE task_id = ?",
                (task_id,),
            )
            row = await cursor.fetchone()
            if not row:
                await conn.rollback()
                return False
            in_progress, retry_count, max_retries = int(row[0]), int(row[1]), int(row[2])
            if in_progress == 1 or retry_count >= max_retries:
                await conn.rollback()
                return False
            await conn.execute(
                """
                UPDATE agent_tasks
                SET retry_in_progress = 1,
                    retry_count = retry_count + 1,
                    status = 'retrying',
                    updated_at = ?
                WHERE task_id = ?
                """,
                (datetime.now(timezone.utc).isoformat(), task_id),
            )
            await conn.commit()
            return True

    async def is_retry_in_progress(self, task_id: str) -> bool:
        await self.ensure_schema()
        async with aiosqlite.connect(self._path) as conn:
            cursor = await conn.execute(
                "SELECT retry_in_progress FROM agent_tasks WHERE task_id = ?",
                (task_id,),
            )
            row = await cursor.fetchone()
        if not row:
            return False
        return int(row[0]) == 1

    async def finish_retry(self, task_id: str, *, status: str) -> None:
        await self.ensure_schema()
        async with aiosqlite.connect(self._path) as conn:
            await conn.execute(
                """
                UPDATE agent_tasks
                SET retry_in_progress = 0,
                    status = ?,
                    updated_at = ?
                WHERE task_id = ?
                """,
                (status, datetime.now(timezone.utc).isoformat(), task_id),
            )
            await conn.commit()

    async def upsert_step(
        self,
        *,
        step_id: str,
        task_id: str,
        tenant_id: str,
        idx: int,
        name: str,
        status: str,
        payload: dict[str, Any] | None = None,
    ) -> None:
        await self.ensure_schema()
        now = datetime.now(timezone.utc).isoformat()
        payload_json = json.dumps(payload or {}, ensure_ascii=False)
        async with aiosqlite.connect(self._path) as conn:
            await conn.execute(
                """
                INSERT INTO agent_steps(step_id, task_id, tenant_id, idx, name, status, payload_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(task_id, idx)
                DO UPDATE SET status=excluded.status, payload_json=excluded.payload_json, updated_at=excluded.updated_at
                """,
                (step_id, task_id, tenant_id, idx, name, status, payload_json, now),
            )
            await conn.commit()


TASK_REPOSITORY = TaskRepository()
