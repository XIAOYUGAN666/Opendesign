from __future__ import annotations

import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, Field


class ThreadRecord(BaseModel):
    thread_id: str
    owner_user_id: str
    status: str = "active"
    title: str = ""
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class RunRecord(BaseModel):
    run_id: str
    thread_id: str
    status: str = "queued"
    trace_id: str
    retry_count: int = 0
    max_retry: int = 3
    final_answer: str | None = None
    error_code: str | None = None
    last_user_message: str = ""
    last_retry_mode: str | None = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class StepRecord(BaseModel):
    step_id: str
    run_id: str
    seq: int
    step_type: str
    status: str = "pending"
    summary: str = ""


class ToolCallRecord(BaseModel):
    tool_call_id: str
    run_id: str
    step_id: str
    tool_name: str
    tool_source: str
    status: str = "initiated"
    input_digest: str
    output_digest: str | None = None


class CitationRecord(BaseModel):
    citation_id: str
    run_id: str
    source_type: str
    source_ref: str
    snippet: str
    confidence: float = Field(ge=0.0, le=1.0)


class MessageRecord(BaseModel):
    message_id: str
    thread_id: str
    role: str
    content: str
    version: int = 1
    edited_from_message_id: str | None = None
    origin_message_id: str | None = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


def _backend_path(raw_path: str) -> str:
    path = Path(raw_path)
    if path.is_absolute():
        return path.as_posix()
    return (Path(__file__).resolve().parents[2] / path).as_posix()


class RunStateStore:
    """Thread/Run/Step/ToolCall/Citation 基础读写接口。"""

    def __init__(self) -> None:
        self._backend = os.getenv("RUN_STATE_BACKEND", "memory").strip().lower() or "memory"
        self._sqlite_path = _backend_path(
            os.getenv("RUN_STATE_SQLITE_PATH", "opendesign-runtime-state.sqlite")
        )
        self._lock = threading.RLock()
        self._threads: dict[str, ThreadRecord] = {}
        self._runs: dict[str, RunRecord] = {}
        self._steps: dict[str, list[StepRecord]] = {}
        self._tool_calls: dict[str, list[ToolCallRecord]] = {}
        self._citations: dict[str, list[CitationRecord]] = {}
        self._messages: dict[str, list[MessageRecord]] = {}
        self._retry_locks: set[str] = set()
        if self._backend == "sqlite":
            self._ensure_sqlite_schema()

    def _connect(self) -> sqlite3.Connection:
        Path(self._sqlite_path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self._sqlite_path, timeout=30)
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_sqlite_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS chat_threads_v1 (
                    thread_id TEXT PRIMARY KEY,
                    owner_user_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_chat_threads_v1_owner_updated
                    ON chat_threads_v1(owner_user_id, updated_at DESC);

                CREATE TABLE IF NOT EXISTS chat_runs_v1 (
                    run_id TEXT PRIMARY KEY,
                    thread_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    trace_id TEXT NOT NULL,
                    retry_count INTEGER NOT NULL,
                    max_retry INTEGER NOT NULL,
                    final_answer TEXT,
                    error_code TEXT,
                    last_user_message TEXT NOT NULL,
                    last_retry_mode TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_chat_runs_v1_thread
                    ON chat_runs_v1(thread_id);

                CREATE TABLE IF NOT EXISTS chat_steps_v1 (
                    step_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    seq INTEGER NOT NULL,
                    step_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    summary TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_chat_steps_v1_run_seq
                    ON chat_steps_v1(run_id, seq);

                CREATE TABLE IF NOT EXISTS chat_tool_calls_v1 (
                    tool_call_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    step_id TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    tool_source TEXT NOT NULL,
                    status TEXT NOT NULL,
                    input_digest TEXT NOT NULL,
                    output_digest TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_chat_tool_calls_v1_run
                    ON chat_tool_calls_v1(run_id);

                CREATE TABLE IF NOT EXISTS chat_citations_v1 (
                    citation_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    source_type TEXT NOT NULL,
                    source_ref TEXT NOT NULL,
                    snippet TEXT NOT NULL,
                    confidence REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_chat_citations_v1_run
                    ON chat_citations_v1(run_id);

                CREATE TABLE IF NOT EXISTS chat_messages_v1 (
                    message_id TEXT PRIMARY KEY,
                    thread_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    edited_from_message_id TEXT,
                    origin_message_id TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_chat_messages_v1_thread_created
                    ON chat_messages_v1(thread_id, created_at);

                CREATE TABLE IF NOT EXISTS chat_retry_locks_v1 (
                    run_id TEXT PRIMARY KEY
                );
                """
            )

    async def upsert_thread(self, payload: ThreadRecord) -> ThreadRecord:
        now = datetime.now(timezone.utc).isoformat()
        merged = payload.model_copy()
        if self._backend == "sqlite":
            with self._lock, self._connect() as conn:
                row = conn.execute(
                    "SELECT created_at FROM chat_threads_v1 WHERE thread_id = ?",
                    (payload.thread_id,),
                ).fetchone()
                if row is not None:
                    merged.created_at = str(row["created_at"])
                merged.updated_at = now
                conn.execute(
                    """
                    INSERT INTO chat_threads_v1(
                        thread_id, owner_user_id, status, title, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(thread_id) DO UPDATE SET
                        owner_user_id=excluded.owner_user_id,
                        status=excluded.status,
                        title=excluded.title,
                        updated_at=excluded.updated_at
                    """,
                    (
                        merged.thread_id,
                        merged.owner_user_id,
                        merged.status,
                        merged.title,
                        merged.created_at,
                        merged.updated_at,
                    ),
                )
            return merged.model_copy()

        current = self._threads.get(payload.thread_id)
        if current is not None:
            merged.created_at = current.created_at
        merged.updated_at = now
        self._threads[payload.thread_id] = merged
        return merged.model_copy()

    async def get_thread(self, *, thread_id: str) -> ThreadRecord | None:
        if self._backend == "sqlite":
            with self._lock, self._connect() as conn:
                row = conn.execute(
                    "SELECT * FROM chat_threads_v1 WHERE thread_id = ?",
                    (thread_id,),
                ).fetchone()
            return ThreadRecord(**dict(row)) if row is not None else None

        value = self._threads.get(thread_id)
        return value.model_copy() if value else None

    async def list_threads(self, *, owner_user_id: str, limit: int = 50) -> list[ThreadRecord]:
        if self._backend == "sqlite":
            with self._lock, self._connect() as conn:
                rows = conn.execute(
                    """
                    SELECT * FROM chat_threads_v1
                    WHERE owner_user_id = ? AND status != 'deleted'
                    ORDER BY updated_at DESC
                    LIMIT ?
                    """,
                    (owner_user_id, max(1, limit)),
                ).fetchall()
            return [ThreadRecord(**dict(row)) for row in rows]

        values = [
            item.model_copy()
            for item in self._threads.values()
            if item.owner_user_id == owner_user_id and item.status != "deleted"
        ]
        values.sort(key=lambda item: item.updated_at, reverse=True)
        return values[: max(1, limit)]

    async def delete_thread(self, *, thread_id: str, owner_user_id: str) -> bool:
        if self._backend == "sqlite":
            now = datetime.now(timezone.utc).isoformat()
            with self._lock, self._connect() as conn:
                row = conn.execute(
                    """
                    SELECT thread_id FROM chat_threads_v1
                    WHERE thread_id = ? AND owner_user_id = ?
                    """,
                    (thread_id, owner_user_id),
                ).fetchone()
                if row is None:
                    return False
                run_ids = [
                    str(item["run_id"])
                    for item in conn.execute(
                        "SELECT run_id FROM chat_runs_v1 WHERE thread_id = ?",
                        (thread_id,),
                    ).fetchall()
                ]
                conn.execute(
                    """
                    UPDATE chat_threads_v1
                    SET status = 'deleted', updated_at = ?
                    WHERE thread_id = ?
                    """,
                    (now, thread_id),
                )
                conn.execute("DELETE FROM chat_messages_v1 WHERE thread_id = ?", (thread_id,))
                for run_id in run_ids:
                    conn.execute("DELETE FROM chat_steps_v1 WHERE run_id = ?", (run_id,))
                    conn.execute("DELETE FROM chat_tool_calls_v1 WHERE run_id = ?", (run_id,))
                    conn.execute("DELETE FROM chat_citations_v1 WHERE run_id = ?", (run_id,))
                    conn.execute("DELETE FROM chat_retry_locks_v1 WHERE run_id = ?", (run_id,))
                conn.execute("DELETE FROM chat_runs_v1 WHERE thread_id = ?", (thread_id,))
            return True

        thread = self._threads.get(thread_id)
        if thread is None or thread.owner_user_id != owner_user_id:
            return False
        thread.status = "deleted"
        thread.updated_at = datetime.now(timezone.utc).isoformat()
        self._messages.pop(thread_id, None)
        run_ids = [run_id for run_id, run in self._runs.items() if run.thread_id == thread_id]
        for run_id in run_ids:
            self._runs.pop(run_id, None)
            self._steps.pop(run_id, None)
            self._tool_calls.pop(run_id, None)
            self._citations.pop(run_id, None)
            self._retry_locks.discard(run_id)
        return True

    async def upsert_run(self, payload: RunRecord) -> RunRecord:
        now = datetime.now(timezone.utc).isoformat()
        merged = payload.model_copy()
        current = await self.get_run(run_id=payload.run_id)
        if current is not None:
            merged.created_at = current.created_at
            if merged.retry_count == 0 and current.retry_count > 0:
                merged.retry_count = current.retry_count
            if merged.max_retry == 3 and current.max_retry != 3:
                merged.max_retry = current.max_retry
            if not merged.last_user_message and current.last_user_message:
                merged.last_user_message = current.last_user_message
            if merged.final_answer is None and current.final_answer is not None:
                merged.final_answer = current.final_answer
            if merged.error_code is None and current.error_code is not None:
                merged.error_code = current.error_code
            if merged.last_retry_mode is None and current.last_retry_mode is not None:
                merged.last_retry_mode = current.last_retry_mode
        merged.updated_at = now

        if self._backend == "sqlite":
            with self._lock, self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO chat_runs_v1(
                        run_id, thread_id, status, trace_id, retry_count, max_retry,
                        final_answer, error_code, last_user_message, last_retry_mode,
                        created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(run_id) DO UPDATE SET
                        thread_id=excluded.thread_id,
                        status=excluded.status,
                        trace_id=excluded.trace_id,
                        retry_count=excluded.retry_count,
                        max_retry=excluded.max_retry,
                        final_answer=excluded.final_answer,
                        error_code=excluded.error_code,
                        last_user_message=excluded.last_user_message,
                        last_retry_mode=excluded.last_retry_mode,
                        updated_at=excluded.updated_at
                    """,
                    (
                        merged.run_id,
                        merged.thread_id,
                        merged.status,
                        merged.trace_id,
                        merged.retry_count,
                        merged.max_retry,
                        merged.final_answer,
                        merged.error_code,
                        merged.last_user_message,
                        merged.last_retry_mode,
                        merged.created_at,
                        merged.updated_at,
                    ),
                )
            return merged.model_copy()

        self._runs[payload.run_id] = merged
        return merged.model_copy()

    async def get_run(self, *, run_id: str) -> RunRecord | None:
        if self._backend == "sqlite":
            with self._lock, self._connect() as conn:
                row = conn.execute(
                    "SELECT * FROM chat_runs_v1 WHERE run_id = ?",
                    (run_id,),
                ).fetchone()
            return RunRecord(**dict(row)) if row is not None else None

        value = self._runs.get(run_id)
        return value.model_copy() if value else None

    async def list_runs(self, *, thread_id: str) -> list[RunRecord]:
        if self._backend == "sqlite":
            with self._lock, self._connect() as conn:
                rows = conn.execute(
                    "SELECT * FROM chat_runs_v1 WHERE thread_id = ? ORDER BY created_at",
                    (thread_id,),
                ).fetchall()
            return [RunRecord(**dict(row)) for row in rows]

        return [item.model_copy() for item in self._runs.values() if item.thread_id == thread_id]

    def acquire_retry_lock(self, *, run_id: str) -> bool:
        if self._backend == "sqlite":
            with self._lock, self._connect() as conn:
                try:
                    conn.execute("INSERT INTO chat_retry_locks_v1(run_id) VALUES (?)", (run_id,))
                except sqlite3.IntegrityError:
                    return False
            return True

        if run_id in self._retry_locks:
            return False
        self._retry_locks.add(run_id)
        return True

    def has_retry_lock(self, *, run_id: str) -> bool:
        if self._backend == "sqlite":
            with self._lock, self._connect() as conn:
                row = conn.execute(
                    "SELECT run_id FROM chat_retry_locks_v1 WHERE run_id = ?",
                    (run_id,),
                ).fetchone()
            return row is not None

        return run_id in self._retry_locks

    def release_retry_lock(self, *, run_id: str) -> None:
        if self._backend == "sqlite":
            with self._lock, self._connect() as conn:
                conn.execute("DELETE FROM chat_retry_locks_v1 WHERE run_id = ?", (run_id,))
            return

        self._retry_locks.discard(run_id)

    async def release_retry_lock_if_terminal(self, *, run_id: str) -> bool:
        run = await self.get_run(run_id=run_id)
        if run is None:
            self.release_retry_lock(run_id=run_id)
            return True
        if run.status in {"completed", "failed_retryable", "failed_terminal", "cancelled"}:
            self.release_retry_lock(run_id=run_id)
            return True
        return False

    async def append_step(self, payload: StepRecord) -> StepRecord:
        if self._backend == "sqlite":
            with self._lock, self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO chat_steps_v1(step_id, run_id, seq, step_type, status, summary)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(step_id) DO UPDATE SET
                        run_id=excluded.run_id,
                        seq=excluded.seq,
                        step_type=excluded.step_type,
                        status=excluded.status,
                        summary=excluded.summary
                    """,
                    (
                        payload.step_id,
                        payload.run_id,
                        payload.seq,
                        payload.step_type,
                        payload.status,
                        payload.summary,
                    ),
                )
            return payload.model_copy()

        bucket = self._steps.setdefault(payload.run_id, [])
        bucket.append(payload.model_copy())
        bucket.sort(key=lambda item: item.seq)
        return payload.model_copy()

    async def list_steps(self, *, run_id: str) -> list[StepRecord]:
        if self._backend == "sqlite":
            with self._lock, self._connect() as conn:
                rows = conn.execute(
                    "SELECT * FROM chat_steps_v1 WHERE run_id = ? ORDER BY seq",
                    (run_id,),
                ).fetchall()
            return [StepRecord(**dict(row)) for row in rows]

        return [item.model_copy() for item in self._steps.get(run_id, [])]

    async def append_tool_call(self, payload: ToolCallRecord) -> ToolCallRecord:
        if self._backend == "sqlite":
            with self._lock, self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO chat_tool_calls_v1(
                        tool_call_id, run_id, step_id, tool_name, tool_source,
                        status, input_digest, output_digest
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(tool_call_id) DO UPDATE SET
                        run_id=excluded.run_id,
                        step_id=excluded.step_id,
                        tool_name=excluded.tool_name,
                        tool_source=excluded.tool_source,
                        status=excluded.status,
                        input_digest=excluded.input_digest,
                        output_digest=excluded.output_digest
                    """,
                    (
                        payload.tool_call_id,
                        payload.run_id,
                        payload.step_id,
                        payload.tool_name,
                        payload.tool_source,
                        payload.status,
                        payload.input_digest,
                        payload.output_digest,
                    ),
                )
            return payload.model_copy()

        bucket = self._tool_calls.setdefault(payload.run_id, [])
        bucket.append(payload.model_copy())
        return payload.model_copy()

    async def list_tool_calls(self, *, run_id: str) -> list[ToolCallRecord]:
        if self._backend == "sqlite":
            with self._lock, self._connect() as conn:
                rows = conn.execute(
                    "SELECT * FROM chat_tool_calls_v1 WHERE run_id = ?",
                    (run_id,),
                ).fetchall()
            return [ToolCallRecord(**dict(row)) for row in rows]

        return [item.model_copy() for item in self._tool_calls.get(run_id, [])]

    async def append_citation(self, payload: CitationRecord) -> CitationRecord:
        if self._backend == "sqlite":
            with self._lock, self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO chat_citations_v1(
                        citation_id, run_id, source_type, source_ref, snippet, confidence
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(citation_id) DO UPDATE SET
                        run_id=excluded.run_id,
                        source_type=excluded.source_type,
                        source_ref=excluded.source_ref,
                        snippet=excluded.snippet,
                        confidence=excluded.confidence
                    """,
                    (
                        payload.citation_id,
                        payload.run_id,
                        payload.source_type,
                        payload.source_ref,
                        payload.snippet,
                        payload.confidence,
                    ),
                )
            return payload.model_copy()

        bucket = self._citations.setdefault(payload.run_id, [])
        bucket.append(payload.model_copy())
        return payload.model_copy()

    async def list_citations(self, *, run_id: str) -> list[CitationRecord]:
        if self._backend == "sqlite":
            with self._lock, self._connect() as conn:
                rows = conn.execute(
                    "SELECT * FROM chat_citations_v1 WHERE run_id = ?",
                    (run_id,),
                ).fetchall()
            return [CitationRecord(**dict(row)) for row in rows]

        return [item.model_copy() for item in self._citations.get(run_id, [])]

    async def append_thread_message(self, payload: MessageRecord) -> MessageRecord:
        message = payload.model_copy()
        if not message.origin_message_id:
            message.origin_message_id = message.message_id

        if self._backend == "sqlite":
            with self._lock, self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO chat_messages_v1(
                        message_id, thread_id, role, content, version,
                        edited_from_message_id, origin_message_id, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(message_id) DO UPDATE SET
                        thread_id=excluded.thread_id,
                        role=excluded.role,
                        content=excluded.content,
                        version=excluded.version,
                        edited_from_message_id=excluded.edited_from_message_id,
                        origin_message_id=excluded.origin_message_id,
                        created_at=excluded.created_at
                    """,
                    (
                        message.message_id,
                        message.thread_id,
                        message.role,
                        message.content,
                        message.version,
                        message.edited_from_message_id,
                        message.origin_message_id,
                        message.created_at,
                    ),
                )
                conn.execute(
                    "UPDATE chat_threads_v1 SET updated_at = ? WHERE thread_id = ?",
                    (message.created_at, message.thread_id),
                )
            return message.model_copy()

        bucket = self._messages.setdefault(payload.thread_id, [])
        bucket.append(message)
        bucket.sort(key=lambda item: item.created_at)
        return message.model_copy()

    async def get_thread_message(self, *, thread_id: str, message_id: str) -> MessageRecord | None:
        if self._backend == "sqlite":
            with self._lock, self._connect() as conn:
                row = conn.execute(
                    """
                    SELECT * FROM chat_messages_v1
                    WHERE thread_id = ? AND message_id = ?
                    """,
                    (thread_id, message_id),
                ).fetchone()
            return MessageRecord(**dict(row)) if row is not None else None

        bucket = self._messages.get(thread_id, [])
        for item in bucket:
            if item.message_id == message_id:
                return item.model_copy()
        return None

    async def edit_thread_message(
        self,
        *,
        thread_id: str,
        message_id: str,
        new_content: str,
    ) -> MessageRecord | None:
        messages = await self.list_thread_messages(thread_id=thread_id, limit=10000)
        target: MessageRecord | None = None
        for item in messages:
            if item.message_id == message_id:
                target = item
                break
        if target is None:
            return None

        origin_id = target.origin_message_id or target.message_id
        related = [
            item for item in messages if (item.origin_message_id or item.message_id) == origin_id
        ]
        next_version = max((item.version for item in related), default=1) + 1
        edited = MessageRecord(
            message_id=f"{origin_id}.v{next_version}",
            thread_id=thread_id,
            role=target.role,
            content=new_content,
            version=next_version,
            edited_from_message_id=target.message_id,
            origin_message_id=origin_id,
        )
        return await self.append_thread_message(edited)

    async def list_thread_messages(self, *, thread_id: str, limit: int = 50) -> list[MessageRecord]:
        if limit <= 0:
            return []
        if self._backend == "sqlite":
            with self._lock, self._connect() as conn:
                rows = conn.execute(
                    """
                    SELECT * FROM (
                        SELECT * FROM chat_messages_v1
                        WHERE thread_id = ?
                        ORDER BY created_at DESC
                        LIMIT ?
                    )
                    ORDER BY created_at
                    """,
                    (thread_id, max(1, limit)),
                ).fetchall()
            return [MessageRecord(**dict(row)) for row in rows]

        bucket = self._messages.get(thread_id, [])
        start = max(0, len(bucket) - limit)
        return [item.model_copy() for item in bucket[start:]]

    @staticmethod
    def _collapse_latest_versions(messages: list[MessageRecord]) -> list[MessageRecord]:
        order: list[str] = []
        latest_by_origin: dict[str, MessageRecord] = {}
        for item in messages:
            origin = item.origin_message_id or item.message_id
            if origin not in latest_by_origin:
                order.append(origin)
            latest_by_origin[origin] = item
        return [latest_by_origin[origin].model_copy() for origin in order]

    async def build_thread_context(self, *, thread_id: str, max_messages: int = 8) -> str:
        messages = await self.list_thread_messages(thread_id=thread_id, limit=200)
        collapsed = self._collapse_latest_versions(messages)
        selected = collapsed[-max(1, max_messages) :]
        lines: list[str] = []
        for item in selected:
            role = item.role.strip().lower() or "unknown"
            content = item.content.strip()
            if not content:
                continue
            lines.append(f"{role}: {content}")
        return "\n".join(lines)

    async def build_thread_context_until_message(
        self,
        *,
        thread_id: str,
        until_message_id: str,
        max_messages: int = 8,
    ) -> str:
        messages = await self.list_thread_messages(thread_id=thread_id, limit=10000)
        if not messages:
            return ""

        target_index = -1
        for index, item in enumerate(messages):
            if item.message_id == until_message_id:
                target_index = index
                break
        if target_index < 0:
            return ""

        selected = messages[: target_index + 1]
        collapsed = self._collapse_latest_versions(selected)
        trimmed = collapsed[-max(1, max_messages) :]
        lines: list[str] = []
        for item in trimmed:
            role = item.role.strip().lower() or "unknown"
            content = item.content.strip()
            if not content:
                continue
            lines.append(f"{role}: {content}")
        return "\n".join(lines)

    def reset_for_tests(self) -> None:
        self._threads.clear()
        self._runs.clear()
        self._steps.clear()
        self._tool_calls.clear()
        self._citations.clear()
        self._messages.clear()
        self._retry_locks.clear()
        if self._backend == "sqlite":
            self._ensure_sqlite_schema()
            with self._lock, self._connect() as conn:
                for table in (
                    "chat_retry_locks_v1",
                    "chat_citations_v1",
                    "chat_tool_calls_v1",
                    "chat_steps_v1",
                    "chat_messages_v1",
                    "chat_runs_v1",
                    "chat_threads_v1",
                ):
                    conn.execute(f"DELETE FROM {table}")


RUN_STATE_STORE = RunStateStore()
