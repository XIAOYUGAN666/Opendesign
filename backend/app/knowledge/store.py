from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.knowledge.models import IndexJob, KnowledgeSource


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


class KnowledgeAdminStore:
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
            CREATE TABLE IF NOT EXISTS knowledge_sources (
              id TEXT PRIMARY KEY,
              type TEXT NOT NULL,
              path_or_url TEXT NOT NULL,
              title TEXT NOT NULL,
              category TEXT NOT NULL,
              enabled INTEGER NOT NULL,
              status TEXT NOT NULL,
              content_hash TEXT NOT NULL,
              last_indexed_at TEXT,
              error TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS index_jobs (
              id TEXT PRIMARY KEY,
              mode TEXT NOT NULL,
              status TEXT NOT NULL,
              progress REAL NOT NULL,
              started_at TEXT NOT NULL,
              finished_at TEXT,
              error TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS thread_capabilities (
              thread_id TEXT PRIMARY KEY,
              dlubal_knowledge_enabled INTEGER NOT NULL,
              rfem_mcp_enabled INTEGER NOT NULL,
              updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tool_audit_logs (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              created_at TEXT NOT NULL,
              server TEXT NOT NULL,
              tool_name TEXT NOT NULL,
              decision TEXT NOT NULL,
              args_json TEXT NOT NULL
            )
            """
        )
        conn.commit()

    def replace_sources(self, sources: Iterable[KnowledgeSource]) -> list[KnowledgeSource]:
        items = list(sources)
        with self._connect() as conn:
            conn.execute("DELETE FROM knowledge_sources")
            conn.executemany(
                """
                INSERT INTO knowledge_sources (
                  id, type, path_or_url, title, category, enabled, status,
                  content_hash, last_indexed_at, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        source.id,
                        source.type,
                        source.path_or_url,
                        source.title,
                        source.category,
                        int(source.enabled),
                        source.status,
                        source.content_hash,
                        source.last_indexed_at,
                        source.error,
                    )
                    for source in items
                ],
            )
            conn.commit()
        return items

    def list_sources(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM knowledge_sources ORDER BY type, category, title"
            ).fetchall()
        return [self._row_to_source(row).to_dict() for row in rows]

    def create_index_job(self, mode: str) -> IndexJob:
        job = IndexJob(
            id=f"{mode}-{datetime.now(UTC).strftime('%Y%m%d%H%M%S%f')}",
            mode=mode,
            status="queued",
            progress=0.0,
            started_at=utc_now(),
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO index_jobs (id, mode, status, progress, started_at, finished_at, error)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job.id,
                    job.mode,
                    job.status,
                    job.progress,
                    job.started_at,
                    job.finished_at,
                    job.error,
                ),
            )
            conn.commit()
        return job

    def list_index_jobs(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM index_jobs ORDER BY started_at DESC LIMIT 50"
            ).fetchall()
        return [dict(row) for row in rows]

    def update_index_job(
        self,
        job_id: str,
        *,
        status: str,
        progress: float,
        error: str | None = None,
        finished: bool = False,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE index_jobs
                SET status = ?, progress = ?, error = ?, finished_at = ?
                WHERE id = ?
                """,
                (
                    status,
                    progress,
                    error,
                    utc_now() if finished else None,
                    job_id,
                ),
            )
            conn.commit()

    def save_thread_capabilities(
        self,
        thread_id: str,
        *,
        dlubal_knowledge_enabled: bool,
        rfem_mcp_enabled: bool,
    ) -> dict[str, Any]:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO thread_capabilities (
                  thread_id, dlubal_knowledge_enabled, rfem_mcp_enabled, updated_at
                ) VALUES (?, ?, ?, ?)
                ON CONFLICT(thread_id) DO UPDATE SET
                  dlubal_knowledge_enabled=excluded.dlubal_knowledge_enabled,
                  rfem_mcp_enabled=excluded.rfem_mcp_enabled,
                  updated_at=excluded.updated_at
                """,
                (
                    thread_id,
                    int(dlubal_knowledge_enabled),
                    int(rfem_mcp_enabled),
                    utc_now(),
                ),
            )
            conn.commit()
        return self.get_thread_capabilities(thread_id)

    def get_thread_capabilities(self, thread_id: str) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM thread_capabilities WHERE thread_id = ?",
                (thread_id,),
            ).fetchone()
        if row is None:
            return {
                "thread_id": thread_id,
                "dlubal_knowledge_enabled": False,
                "rfem_mcp_enabled": False,
            }
        return {
            "thread_id": row["thread_id"],
            "dlubal_knowledge_enabled": bool(row["dlubal_knowledge_enabled"]),
            "rfem_mcp_enabled": bool(row["rfem_mcp_enabled"]),
            "updated_at": row["updated_at"],
        }

    def _row_to_source(self, row: sqlite3.Row) -> KnowledgeSource:
        return KnowledgeSource(
            id=row["id"],
            type=row["type"],
            path_or_url=row["path_or_url"],
            title=row["title"],
            category=row["category"],
            enabled=bool(row["enabled"]),
            status=row["status"],
            content_hash=row["content_hash"],
            last_indexed_at=row["last_indexed_at"],
            error=row["error"],
        )
