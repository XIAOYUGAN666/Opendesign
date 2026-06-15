from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


class ThreadCapabilityStore:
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
            CREATE TABLE IF NOT EXISTS thread_capabilities (
              thread_id TEXT PRIMARY KEY,
              web_search_enabled INTEGER NOT NULL DEFAULT 0,
              knowledge_enabled INTEGER NOT NULL,
              updated_at TEXT NOT NULL
            )
            """
        )
        columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(thread_capabilities)").fetchall()
        }
        if "web_search_enabled" not in columns:
            conn.execute(
                "ALTER TABLE thread_capabilities "
                "ADD COLUMN web_search_enabled INTEGER NOT NULL DEFAULT 0"
            )
            columns.add("web_search_enabled")
        if "knowledge_enabled" not in columns:
            conn.execute(
                "ALTER TABLE thread_capabilities "
                "ADD COLUMN knowledge_enabled INTEGER NOT NULL DEFAULT 0"
            )
            if "dlubal_knowledge_enabled" in columns:
                conn.execute(
                    "UPDATE thread_capabilities "
                    "SET knowledge_enabled = dlubal_knowledge_enabled"
                )
            columns.add("knowledge_enabled")
        if {"rfem_mcp_enabled", "dlubal_knowledge_enabled"}.intersection(columns):
            self._drop_legacy_columns(conn)
        conn.commit()

    def _drop_legacy_columns(self, conn: sqlite3.Connection) -> None:
        conn.execute("DROP TABLE IF EXISTS thread_capabilities_new")
        conn.execute(
            """
            CREATE TABLE thread_capabilities_new (
              thread_id TEXT PRIMARY KEY,
              web_search_enabled INTEGER NOT NULL DEFAULT 0,
              knowledge_enabled INTEGER NOT NULL,
              updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            INSERT INTO thread_capabilities_new (
              thread_id, web_search_enabled, knowledge_enabled, updated_at
            )
            SELECT thread_id, web_search_enabled, knowledge_enabled, updated_at
            FROM thread_capabilities
            """
        )
        conn.execute("DROP TABLE thread_capabilities")
        conn.execute("ALTER TABLE thread_capabilities_new RENAME TO thread_capabilities")

    def save(
        self,
        thread_id: str,
        *,
        web_search_enabled: bool,
        knowledge_enabled: bool,
    ) -> dict[str, Any]:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO thread_capabilities (
                  thread_id, web_search_enabled, knowledge_enabled, updated_at
                ) VALUES (?, ?, ?, ?)
                ON CONFLICT(thread_id) DO UPDATE SET
                  web_search_enabled=excluded.web_search_enabled,
                  knowledge_enabled=excluded.knowledge_enabled,
                  updated_at=excluded.updated_at
                """,
                (
                    thread_id,
                    int(web_search_enabled),
                    int(knowledge_enabled),
                    utc_now(),
                ),
            )
            conn.commit()
        return self.get(thread_id)

    def get(self, thread_id: str) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM thread_capabilities WHERE thread_id = ?",
                (thread_id,),
            ).fetchone()
        if row is None:
            return {
                "thread_id": thread_id,
                "web_search_enabled": False,
                "knowledge_enabled": False,
            }
        return {
            "thread_id": row["thread_id"],
            "web_search_enabled": bool(row["web_search_enabled"]),
            "knowledge_enabled": bool(row["knowledge_enabled"]),
            "updated_at": row["updated_at"],
        }
