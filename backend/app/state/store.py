from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any

import aiosqlite
from langgraph.store.memory import InMemoryStore


class RunStateStore:
	def __init__(self) -> None:
		self._backend = os.getenv("RUN_STATE_BACKEND", "memory").strip().lower() or "memory"
		self._sqlite_path = os.getenv("RUN_STATE_SQLITE_PATH", "./opendesign-runtime-state.sqlite")
		self._memory_pending: dict[str, dict[str, Any]] = {}

	async def save_pending(self, *, thread_id: str, payload: dict[str, Any]) -> None:
		if self._backend == "sqlite":
			await self._save_pending_sqlite(thread_id=thread_id, payload=payload)
			return
		self._memory_pending[thread_id] = dict(payload)

	async def load_pending(self, *, thread_id: str) -> dict[str, Any] | None:
		if self._backend == "sqlite":
			return await self._load_pending_sqlite(thread_id=thread_id)
		value = self._memory_pending.get(thread_id)
		return dict(value) if isinstance(value, dict) else None

	async def clear_pending(self, *, thread_id: str) -> None:
		if self._backend == "sqlite":
			await self._clear_pending_sqlite(thread_id=thread_id)
			return
		self._memory_pending.pop(thread_id, None)

	async def _save_pending_sqlite(self, *, thread_id: str, payload: dict[str, Any]) -> None:
		await self._ensure_sqlite_schema()
		async with aiosqlite.connect(self._sqlite_path) as conn:
			await conn.execute(
				"""
				INSERT INTO pending_runs(thread_id, payload_json, updated_at)
				VALUES (?, ?, ?)
				ON CONFLICT(thread_id)
				DO UPDATE SET payload_json=excluded.payload_json, updated_at=excluded.updated_at
				""",
				(
					thread_id,
					json.dumps(payload, ensure_ascii=False),
					datetime.now(timezone.utc).isoformat(),
				),
			)
			await conn.commit()

	async def _load_pending_sqlite(self, *, thread_id: str) -> dict[str, Any] | None:
		await self._ensure_sqlite_schema()
		async with aiosqlite.connect(self._sqlite_path) as conn:
			cursor = await conn.execute(
				"SELECT payload_json FROM pending_runs WHERE thread_id = ?",
				(thread_id,),
			)
			row = await cursor.fetchone()
		if not row:
			return None
		payload_json = row[0]
		try:
			data = json.loads(payload_json)
		except json.JSONDecodeError:
			return None
		return data if isinstance(data, dict) else None

	async def _clear_pending_sqlite(self, *, thread_id: str) -> None:
		await self._ensure_sqlite_schema()
		async with aiosqlite.connect(self._sqlite_path) as conn:
			await conn.execute("DELETE FROM pending_runs WHERE thread_id = ?", (thread_id,))
			await conn.commit()

	async def _ensure_sqlite_schema(self) -> None:
		async with aiosqlite.connect(self._sqlite_path) as conn:
			await conn.execute(
				"""
				CREATE TABLE IF NOT EXISTS pending_runs (
					thread_id TEXT PRIMARY KEY,
					payload_json TEXT NOT NULL,
					updated_at TEXT NOT NULL
				)
				"""
			)
			await conn.commit()


STORE = InMemoryStore()
RUN_STATE_STORE = RunStateStore()
