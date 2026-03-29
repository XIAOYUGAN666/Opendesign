from __future__ import annotations

import json
import os
from importlib import import_module
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

aiosqlite = import_module("aiosqlite")


@dataclass(slots=True)
class AssistantSessionRecord:
    session_id: str
    tenant_id: str
    owner_user_id: str
    created_at: str
    updated_at: str
    last_task_id: str | None


class AssistantRuntimeStore:
    def __init__(self) -> None:
        backend_dir = Path(__file__).resolve().parents[2]
        default_sqlite_path = str((backend_dir / "opendesign-runtime-state.sqlite").resolve())
        self._path = os.getenv("TASK_STATE_SQLITE_PATH", default_sqlite_path)

    async def ensure_schema(self) -> None:
        async with aiosqlite.connect(self._path) as conn:
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS assistant_sessions (
                    session_id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    owner_user_id TEXT NOT NULL,
                    last_task_id TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS assistant_messages (
                    message_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    stream_state TEXT NOT NULL,
                    metadata_json TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS assistant_retention_audit (
                    event_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    tenant_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    details_json TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            await conn.commit()

    async def ensure_session(self, *, session_id: str, tenant_id: str, owner_user_id: str) -> None:
        await self.ensure_schema()
        now = datetime.now(timezone.utc).isoformat()
        async with aiosqlite.connect(self._path) as conn:
            await conn.execute(
                """
                INSERT INTO assistant_sessions(session_id, tenant_id, owner_user_id, last_task_id, created_at, updated_at)
                VALUES (?, ?, ?, NULL, ?, ?)
                ON CONFLICT(session_id)
                DO UPDATE SET updated_at=excluded.updated_at
                """,
                (session_id, tenant_id, owner_user_id, now, now),
            )
            await conn.commit()

    async def set_last_task(self, *, session_id: str, task_id: str) -> None:
        await self.ensure_schema()
        async with aiosqlite.connect(self._path) as conn:
            await conn.execute(
                """
                UPDATE assistant_sessions
                SET last_task_id = ?, updated_at = ?
                WHERE session_id = ?
                """,
                (task_id, datetime.now(timezone.utc).isoformat(), session_id),
            )
            await conn.commit()

    async def append_message(
        self,
        *,
        message_id: str,
        session_id: str,
        role: str,
        content: str,
        stream_state: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        await self.ensure_schema()
        async with aiosqlite.connect(self._path) as conn:
            await conn.execute(
                """
                INSERT INTO assistant_messages(message_id, session_id, role, content, stream_state, metadata_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    message_id,
                    session_id,
                    role,
                    content,
                    stream_state,
                    json.dumps(metadata or {}, ensure_ascii=False),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            await conn.commit()

    async def get_session(self, *, session_id: str) -> AssistantSessionRecord | None:
        await self.ensure_schema()
        async with aiosqlite.connect(self._path) as conn:
            cursor = await conn.execute(
                """
                SELECT session_id, tenant_id, owner_user_id, created_at, updated_at, last_task_id
                FROM assistant_sessions
                WHERE session_id = ?
                """,
                (session_id,),
            )
            row = await cursor.fetchone()
        if not row:
            return None
        return AssistantSessionRecord(
            session_id=row[0],
            tenant_id=row[1],
            owner_user_id=row[2],
            created_at=row[3],
            updated_at=row[4],
            last_task_id=row[5],
        )

    async def list_messages(self, *, session_id: str) -> list[dict[str, Any]]:
        await self.ensure_schema()
        async with aiosqlite.connect(self._path) as conn:
            cursor = await conn.execute(
                """
                SELECT message_id, role, content, stream_state, metadata_json, created_at
                FROM assistant_messages
                WHERE session_id = ?
                ORDER BY created_at ASC
                """,
                (session_id,),
            )
            rows = await cursor.fetchall()

        result: list[dict[str, Any]] = []
        for row in rows:
            metadata: dict[str, Any] = {}
            if row[4]:
                try:
                    raw = json.loads(row[4])
                    if isinstance(raw, dict):
                        metadata = raw
                except json.JSONDecodeError:
                    metadata = {}

            result.append(
                {
                    "message_id": row[0],
                    "role": row[1],
                    "content": row[2],
                    "stream_state": row[3],
                    "metadata": metadata,
                    "created_at": row[5],
                }
            )
        return result

    async def list_sessions(self, *, limit: int = 1000) -> list[AssistantSessionRecord]:
        await self.ensure_schema()
        async with aiosqlite.connect(self._path) as conn:
            cursor = await conn.execute(
                """
                SELECT session_id, tenant_id, owner_user_id, created_at, updated_at, last_task_id
                FROM assistant_sessions
                ORDER BY created_at ASC
                LIMIT ?
                """,
                (limit,),
            )
            rows = await cursor.fetchall()

        records: list[AssistantSessionRecord] = []
        for row in rows:
            records.append(
                AssistantSessionRecord(
                    session_id=row[0],
                    tenant_id=row[1],
                    owner_user_id=row[2],
                    created_at=row[3],
                    updated_at=row[4],
                    last_task_id=row[5],
                )
            )
        return records

    async def delete_session(self, *, session_id: str) -> None:
        await self.ensure_schema()
        async with aiosqlite.connect(self._path) as conn:
            await conn.execute("DELETE FROM assistant_messages WHERE session_id = ?", (session_id,))
            await conn.execute("DELETE FROM assistant_sessions WHERE session_id = ?", (session_id,))
            await conn.commit()

    async def append_retention_audit(
        self,
        *,
        session_id: str,
        tenant_id: str,
        action: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        await self.ensure_schema()
        now = datetime.now(timezone.utc).isoformat()
        async with aiosqlite.connect(self._path) as conn:
            await conn.execute(
                """
                INSERT INTO assistant_retention_audit(event_id, session_id, tenant_id, action, details_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    f"ret_{uuid.uuid4().hex[:12]}",
                    session_id,
                    tenant_id,
                    action,
                    json.dumps(details or {}, ensure_ascii=False),
                    now,
                ),
            )
            await conn.commit()

    async def list_retention_audit(self, *, limit: int = 100) -> list[dict[str, Any]]:
        await self.ensure_schema()
        async with aiosqlite.connect(self._path) as conn:
            cursor = await conn.execute(
                """
                SELECT event_id, session_id, tenant_id, action, details_json, created_at
                FROM assistant_retention_audit
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = await cursor.fetchall()

        result: list[dict[str, Any]] = []
        for row in rows:
            details: dict[str, Any] = {}
            if row[4]:
                try:
                    loaded = json.loads(row[4])
                    if isinstance(loaded, dict):
                        details = loaded
                except json.JSONDecodeError:
                    details = {}
            result.append(
                {
                    "event_id": row[0],
                    "session_id": row[1],
                    "tenant_id": row[2],
                    "action": row[3],
                    "details": details,
                    "created_at": row[5],
                }
            )
        return result


ASSISTANT_RUNTIME_STORE = AssistantRuntimeStore()
