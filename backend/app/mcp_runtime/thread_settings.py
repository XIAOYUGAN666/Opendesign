from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.mcp_runtime.models import ThreadConnectorSettings, ThreadMcpSettings


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError("tool settings must be lists")
    return [str(item) for item in value]


def _parse_connector_settings(value: Any) -> ThreadConnectorSettings:
    if isinstance(value, ThreadConnectorSettings):
        return value
    if not isinstance(value, dict):
        raise ValueError("connector settings must be mappings")
    profile = value.get("profile")
    return ThreadConnectorSettings(
        enabled=bool(value.get("enabled", False)),
        profile=str(profile) if profile not in (None, "") else None,
        enabled_tools=_string_list(value.get("enabled_tools")),
        disabled_tools=_string_list(value.get("disabled_tools")),
    )


def _connector_to_json(value: ThreadConnectorSettings) -> dict[str, Any]:
    return {
        "enabled": value.enabled,
        "profile": value.profile,
        "enabled_tools": list(value.enabled_tools),
        "disabled_tools": list(value.disabled_tools),
    }


class ThreadMcpSettingsStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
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
                    catalog_revision TEXT NOT NULL,
                    connectors_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    def get(self, thread_id: str) -> ThreadMcpSettings:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM thread_mcp_settings WHERE thread_id = ?",
                (thread_id,),
            ).fetchone()
        if row is None:
            return ThreadMcpSettings(thread_id=thread_id, updated_at=_utc_now())

        raw_connectors = json.loads(row["connectors_json"])
        if not isinstance(raw_connectors, dict):
            raise ValueError("stored connector settings must be a mapping")
        connectors = {
            str(connector_id): _parse_connector_settings(settings)
            for connector_id, settings in raw_connectors.items()
        }
        return ThreadMcpSettings(
            thread_id=row["thread_id"],
            catalog_revision=row["catalog_revision"],
            connectors=connectors,
            updated_at=row["updated_at"],
        )

    def save(
        self,
        thread_id: str,
        catalog_revision: str,
        connectors: dict[str, Any],
    ) -> ThreadMcpSettings:
        parsed = {
            str(connector_id): _parse_connector_settings(settings)
            for connector_id, settings in connectors.items()
        }
        connectors_json = _json_dumps(
            {
                connector_id: _connector_to_json(settings)
                for connector_id, settings in parsed.items()
            }
        )
        updated_at = _utc_now()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO thread_mcp_settings
                    (thread_id, catalog_revision, connectors_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(thread_id) DO UPDATE SET
                    catalog_revision = excluded.catalog_revision,
                    connectors_json = excluded.connectors_json,
                    updated_at = excluded.updated_at
                """,
                (thread_id, catalog_revision, connectors_json, updated_at),
            )
        return self.get(thread_id)
