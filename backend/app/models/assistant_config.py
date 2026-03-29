from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib import import_module
from pathlib import Path
from typing import Any

aiosqlite = import_module("aiosqlite")


@dataclass(slots=True)
class AssistantConfigVersion:
    version_id: str
    tenant_id: str
    model_profile: str
    prompt_template: str
    tool_profile: str
    note: str
    active: bool
    created_by: str
    created_at: str


class AssistantConfigStore:
    def __init__(self) -> None:
        backend_dir = Path(__file__).resolve().parents[2]
        default_sqlite_path = str((backend_dir / "opendesign-runtime-state.sqlite").resolve())
        self._path = os.getenv("TASK_STATE_SQLITE_PATH", default_sqlite_path)

    async def ensure_schema(self) -> None:
        async with aiosqlite.connect(self._path) as conn:
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS assistant_config_versions (
                    version_id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    config_json TEXT NOT NULL,
                    active INTEGER NOT NULL,
                    note TEXT NOT NULL,
                    created_by TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS assistant_config_audit (
                    event_id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    version_id TEXT NOT NULL,
                    actor_user_id TEXT NOT NULL,
                    payload_json TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            await conn.commit()

    async def create_version(
        self,
        *,
        tenant_id: str,
        actor_user_id: str,
        model_profile: str,
        prompt_template: str,
        tool_profile: str,
        note: str,
    ) -> AssistantConfigVersion:
        await self.ensure_schema()
        now = datetime.now(timezone.utc).isoformat()
        version_id = f"cfg_{uuid.uuid4().hex[:12]}"
        config_json = json.dumps(
            {
                "model_profile": model_profile,
                "prompt_template": prompt_template,
                "tool_profile": tool_profile,
            },
            ensure_ascii=False,
        )

        async with aiosqlite.connect(self._path) as conn:
            await conn.execute(
                "UPDATE assistant_config_versions SET active = 0 WHERE tenant_id = ?",
                (tenant_id,),
            )
            await conn.execute(
                """
                INSERT INTO assistant_config_versions(version_id, tenant_id, config_json, active, note, created_by, created_at)
                VALUES (?, ?, ?, 1, ?, ?, ?)
                """,
                (version_id, tenant_id, config_json, note, actor_user_id, now),
            )
            await self._append_audit(
                conn,
                tenant_id=tenant_id,
                action="create",
                version_id=version_id,
                actor_user_id=actor_user_id,
                payload={"note": note},
                created_at=now,
            )
            await conn.commit()

        return AssistantConfigVersion(
            version_id=version_id,
            tenant_id=tenant_id,
            model_profile=model_profile,
            prompt_template=prompt_template,
            tool_profile=tool_profile,
            note=note,
            active=True,
            created_by=actor_user_id,
            created_at=now,
        )

    async def rollback_version(self, *, tenant_id: str, actor_user_id: str, version_id: str) -> AssistantConfigVersion | None:
        await self.ensure_schema()
        now = datetime.now(timezone.utc).isoformat()
        async with aiosqlite.connect(self._path) as conn:
            cursor = await conn.execute(
                """
                SELECT config_json, note, created_by, created_at
                FROM assistant_config_versions
                WHERE tenant_id = ? AND version_id = ?
                """,
                (tenant_id, version_id),
            )
            row = await cursor.fetchone()
            if not row:
                return None

            await conn.execute("UPDATE assistant_config_versions SET active = 0 WHERE tenant_id = ?", (tenant_id,))
            await conn.execute(
                "UPDATE assistant_config_versions SET active = 1 WHERE tenant_id = ? AND version_id = ?",
                (tenant_id, version_id),
            )
            await self._append_audit(
                conn,
                tenant_id=tenant_id,
                action="rollback",
                version_id=version_id,
                actor_user_id=actor_user_id,
                payload={},
                created_at=now,
            )
            await conn.commit()

        payload = json.loads(row[0])
        return AssistantConfigVersion(
            version_id=version_id,
            tenant_id=tenant_id,
            model_profile=str(payload.get("model_profile", "")),
            prompt_template=str(payload.get("prompt_template", "")),
            tool_profile=str(payload.get("tool_profile", "")),
            note=str(row[1] or ""),
            active=True,
            created_by=str(row[2]),
            created_at=str(row[3]),
        )

    async def get_active(self, *, tenant_id: str) -> AssistantConfigVersion | None:
        await self.ensure_schema()
        async with aiosqlite.connect(self._path) as conn:
            cursor = await conn.execute(
                """
                SELECT version_id, config_json, note, created_by, created_at
                FROM assistant_config_versions
                WHERE tenant_id = ? AND active = 1
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (tenant_id,),
            )
            row = await cursor.fetchone()

        if not row:
            return None

        payload = json.loads(row[1])
        return AssistantConfigVersion(
            version_id=str(row[0]),
            tenant_id=tenant_id,
            model_profile=str(payload.get("model_profile", "")),
            prompt_template=str(payload.get("prompt_template", "")),
            tool_profile=str(payload.get("tool_profile", "")),
            note=str(row[2] or ""),
            active=True,
            created_by=str(row[3]),
            created_at=str(row[4]),
        )

    async def list_audit(self, *, tenant_id: str, limit: int = 50) -> list[dict[str, Any]]:
        await self.ensure_schema()
        async with aiosqlite.connect(self._path) as conn:
            cursor = await conn.execute(
                """
                SELECT event_id, action, version_id, actor_user_id, payload_json, created_at
                FROM assistant_config_audit
                WHERE tenant_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (tenant_id, limit),
            )
            rows = await cursor.fetchall()

        events: list[dict[str, Any]] = []
        for row in rows:
            payload = {}
            if row[4]:
                try:
                    loaded = json.loads(row[4])
                    if isinstance(loaded, dict):
                        payload = loaded
                except json.JSONDecodeError:
                    payload = {}
            events.append(
                {
                    "event_id": row[0],
                    "action": row[1],
                    "version_id": row[2],
                    "actor_user_id": row[3],
                    "payload": payload,
                    "created_at": row[5],
                }
            )
        return events

    async def _append_audit(
        self,
        conn: Any,
        *,
        tenant_id: str,
        action: str,
        version_id: str,
        actor_user_id: str,
        payload: dict[str, Any],
        created_at: str,
    ) -> None:
        await conn.execute(
            """
            INSERT INTO assistant_config_audit(event_id, tenant_id, action, version_id, actor_user_id, payload_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"aud_{uuid.uuid4().hex[:12]}",
                tenant_id,
                action,
                version_id,
                actor_user_id,
                json.dumps(payload, ensure_ascii=False),
                created_at,
            ),
        )


ASSISTANT_CONFIG_STORE = AssistantConfigStore()
