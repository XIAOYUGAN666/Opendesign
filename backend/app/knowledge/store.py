from __future__ import annotations

import json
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
              chunk_count INTEGER NOT NULL DEFAULT 0,
              last_indexed_at TEXT,
              error TEXT
            )
            """
        )
        source_columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(knowledge_sources)").fetchall()
        }
        if "chunk_count" not in source_columns:
            conn.execute(
                "ALTER TABLE knowledge_sources "
                "ADD COLUMN chunk_count INTEGER NOT NULL DEFAULT 0"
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
              web_search_enabled INTEGER NOT NULL DEFAULT 0,
              dlubal_knowledge_enabled INTEGER NOT NULL,
              updated_at TEXT NOT NULL
            )
            """
        )
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(thread_capabilities)").fetchall()
        }
        if "web_search_enabled" not in columns:
            conn.execute(
                "ALTER TABLE thread_capabilities "
                "ADD COLUMN web_search_enabled INTEGER NOT NULL DEFAULT 0"
            )
            columns.add("web_search_enabled")
        if "rfem_mcp_enabled" in columns:
            self._drop_thread_capabilities_legacy_rfem_column(conn)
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
        audit_columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(tool_audit_logs)").fetchall()
        }
        if "thread_id" not in audit_columns:
            conn.execute("ALTER TABLE tool_audit_logs ADD COLUMN thread_id TEXT")
        if "run_id" not in audit_columns:
            conn.execute("ALTER TABLE tool_audit_logs ADD COLUMN run_id TEXT")
        conn.commit()

    def _drop_thread_capabilities_legacy_rfem_column(self, conn: sqlite3.Connection) -> None:
        conn.execute("DROP TABLE IF EXISTS thread_capabilities_new")
        conn.execute(
            """
            CREATE TABLE thread_capabilities_new (
              thread_id TEXT PRIMARY KEY,
              web_search_enabled INTEGER NOT NULL DEFAULT 0,
              dlubal_knowledge_enabled INTEGER NOT NULL,
              updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            INSERT INTO thread_capabilities_new (
              thread_id, web_search_enabled, dlubal_knowledge_enabled, updated_at
            )
            SELECT thread_id, web_search_enabled, dlubal_knowledge_enabled, updated_at
            FROM thread_capabilities
            """
        )
        conn.execute("DROP TABLE thread_capabilities")
        conn.execute("ALTER TABLE thread_capabilities_new RENAME TO thread_capabilities")

    def replace_sources(self, sources: Iterable[KnowledgeSource]) -> list[KnowledgeSource]:
        items = list(sources)
        with self._connect() as conn:
            existing_sources = {
                row["id"]: self._row_to_source(row)
                for row in conn.execute("SELECT * FROM knowledge_sources").fetchall()
            }
            incoming_ids = {source.id for source in items}
            removed_source = bool(set(existing_sources) - incoming_ids)
            added_source = any(source.id not in existing_sources for source in items)
            changed_source = any(
                existing_sources[source.id].content_hash != source.content_hash
                for source in items
                if source.id in existing_sources
            )
            index_is_stale = removed_source or changed_source or added_source
            for source in items:
                existing = existing_sources.get(source.id)
                if existing and existing.content_hash == source.content_hash:
                    source.status = existing.status
                    source.chunk_count = existing.chunk_count
                    source.last_indexed_at = existing.last_indexed_at
                    source.error = existing.error
                    if index_is_stale and source.status == "indexed":
                        source.status = "stale"
            conn.execute("DELETE FROM knowledge_sources")
            conn.executemany(
                """
                INSERT INTO knowledge_sources (
                  id, type, path_or_url, title, category, enabled, status,
                  content_hash, chunk_count, last_indexed_at, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                        source.chunk_count,
                        source.last_indexed_at,
                        source.error,
                    )
                    for source in items
                ],
            )
            conn.commit()
        return items

    def upsert_sources(self, sources: Iterable[KnowledgeSource]) -> list[KnowledgeSource]:
        items = list(sources)
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO knowledge_sources (
                  id, type, path_or_url, title, category, enabled, status,
                  content_hash, chunk_count, last_indexed_at, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                  type=excluded.type,
                  path_or_url=excluded.path_or_url,
                  title=excluded.title,
                  category=excluded.category,
                  enabled=excluded.enabled,
                  status=excluded.status,
                  content_hash=excluded.content_hash,
                  chunk_count=excluded.chunk_count,
                  last_indexed_at=COALESCE(
                    excluded.last_indexed_at,
                    knowledge_sources.last_indexed_at
                  ),
                  error=excluded.error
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
                        source.chunk_count,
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

    def update_source_index_state(
        self,
        source_id: str,
        *,
        status: str,
        error: str | None = None,
        indexed: bool = False,
        chunk_count: int | None = None,
    ) -> None:
        chunk_value = 0 if status == "failed" and chunk_count is None else chunk_count
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE knowledge_sources
                SET status = ?,
                    error = ?,
                    chunk_count = COALESCE(?, chunk_count),
                    last_indexed_at = COALESCE(?, last_indexed_at)
                WHERE id = ?
                """,
                (status, error, chunk_value, utc_now() if indexed else None, source_id),
            )
            conn.commit()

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

    def get_knowledge_status(self) -> dict[str, Any]:
        with self._connect() as conn:
            source_rows = conn.execute(
                "SELECT * FROM knowledge_sources WHERE enabled = 1"
            ).fetchall()
            job_rows = conn.execute(
                "SELECT * FROM index_jobs ORDER BY started_at DESC LIMIT 1"
            ).fetchall()

        enabled_sources = [self._row_to_source(row).to_dict() for row in source_rows]
        latest_job = dict(job_rows[0]) if job_rows else None
        enabled_source_count = len(enabled_sources)
        indexed_sources = [
            source
            for source in enabled_sources
            if source["status"] == "indexed" and source["chunk_count"] > 0
        ]
        indexed_source_count = len(indexed_sources)
        chunk_count = sum(int(source["chunk_count"]) for source in enabled_sources)
        indexed_at_values = [
            source["last_indexed_at"]
            for source in enabled_sources
            if source["last_indexed_at"] is not None
        ]
        last_indexed_at = max(indexed_at_values) if indexed_at_values else None
        error = next(
            (source["error"] for source in enabled_sources if source.get("error")),
            None,
        )

        if enabled_source_count == 0:
            status = "no_sources"
        elif latest_job and latest_job["status"] in {"queued", "running"}:
            status = "indexing"
        elif error and indexed_source_count == 0:
            status = "failed"
        elif chunk_count <= 0:
            status = "no_index"
        elif indexed_source_count < enabled_source_count:
            status = "stale"
        else:
            status = "ready"

        return {
            "status": status,
            "enabled_source_count": enabled_source_count,
            "indexed_source_count": indexed_source_count,
            "chunk_count": chunk_count,
            "last_indexed_at": last_indexed_at,
            "latest_job": latest_job,
            "error": error,
        }

    def list_tool_audit_logs(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM tool_audit_logs ORDER BY created_at DESC, id DESC LIMIT 100"
            ).fetchall()
        return [dict(row) for row in rows]

    def record_tool_audit_log(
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
        created_at = utc_now()
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO tool_audit_logs (
                  created_at, thread_id, run_id, server, tool_name, decision, args_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (created_at, thread_id, run_id, server, tool_name, decision, args_json),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM tool_audit_logs WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
        return dict(row)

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
        web_search_enabled: bool,
        dlubal_knowledge_enabled: bool,
    ) -> dict[str, Any]:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO thread_capabilities (
                  thread_id, web_search_enabled, dlubal_knowledge_enabled, updated_at
                ) VALUES (?, ?, ?, ?)
                ON CONFLICT(thread_id) DO UPDATE SET
                  web_search_enabled=excluded.web_search_enabled,
                  dlubal_knowledge_enabled=excluded.dlubal_knowledge_enabled,
                  updated_at=excluded.updated_at
                """,
                (
                    thread_id,
                    int(web_search_enabled),
                    int(dlubal_knowledge_enabled),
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
                "web_search_enabled": False,
                "dlubal_knowledge_enabled": False,
            }
        return {
            "thread_id": row["thread_id"],
            "web_search_enabled": bool(row["web_search_enabled"]),
            "dlubal_knowledge_enabled": bool(row["dlubal_knowledge_enabled"]),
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
            chunk_count=int(row["chunk_count"]),
            last_indexed_at=row["last_indexed_at"],
            error=row["error"],
        )
