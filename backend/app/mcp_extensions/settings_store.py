from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app.mcp_extensions.models import ThreadMcpSettings


class ThreadMcpSettingsStore:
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
                CREATE TABLE IF NOT EXISTS thread_mcp_settings (
                    thread_id TEXT PRIMARY KEY,
                    enabled_connectors TEXT NOT NULL,
                    enabled_tools TEXT NOT NULL,
                    disabled_tools TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    def save(
        self,
        *,
        thread_id: str,
        enabled_connectors: list[str],
        enabled_tools: dict[str, list[str]],
        disabled_tools: dict[str, list[str]],
    ) -> ThreadMcpSettings:
        updated_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO thread_mcp_settings
                    (thread_id, enabled_connectors, enabled_tools, disabled_tools, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(thread_id) DO UPDATE SET
                    enabled_connectors = excluded.enabled_connectors,
                    enabled_tools = excluded.enabled_tools,
                    disabled_tools = excluded.disabled_tools,
                    updated_at = excluded.updated_at
                """,
                (
                    thread_id,
                    json.dumps(enabled_connectors, ensure_ascii=False),
                    json.dumps(enabled_tools, ensure_ascii=False),
                    json.dumps(disabled_tools, ensure_ascii=False),
                    updated_at,
                ),
            )
        return self.get(thread_id)

    def get(self, thread_id: str) -> ThreadMcpSettings:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM thread_mcp_settings WHERE thread_id = ?",
                (thread_id,),
            ).fetchone()
        if row is None:
            return ThreadMcpSettings(
                thread_id=thread_id,
                enabled_connectors=[],
                enabled_tools={},
                disabled_tools={},
                updated_at="",
            )
        return ThreadMcpSettings(
            thread_id=row["thread_id"],
            enabled_connectors=json.loads(row["enabled_connectors"]),
            enabled_tools=json.loads(row["enabled_tools"]),
            disabled_tools=json.loads(row["disabled_tools"]),
            updated_at=row["updated_at"],
        )
