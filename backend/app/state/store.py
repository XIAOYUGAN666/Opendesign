from __future__ import annotations

import json
import os
from pathlib import Path
from datetime import datetime, timezone
from typing import Any

import aiosqlite
from langgraph.store.memory import InMemoryStore


class RunStateStore:
	"""保存中断恢复所需的最小运行上下文。"""

	def __init__(self) -> None:
		# 默认 memory；需要跨进程/重启恢复时切换 sqlite。
		self._backend = os.getenv("RUN_STATE_BACKEND", "memory").strip().lower() or "memory"
		backend_dir = Path(__file__).resolve().parents[2]
		default_sqlite_path = str((backend_dir / "opendesign-runtime-state.sqlite").resolve())
		self._sqlite_path = os.getenv("RUN_STATE_SQLITE_PATH", default_sqlite_path)
		self._memory_pending: dict[str, dict[str, Any]] = {}
		self._memory_events: dict[str, list[dict[str, Any]]] = {}
		self._event_window_size = int(os.getenv("RUN_EVENT_WINDOW_SIZE", "200"))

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
			await conn.execute(
				"""
				CREATE TABLE IF NOT EXISTS run_events (
					thread_id TEXT NOT NULL,
					seq INTEGER NOT NULL,
					event_json TEXT NOT NULL,
					updated_at TEXT NOT NULL,
					PRIMARY KEY(thread_id, seq)
				)
				"""
			)
			await conn.commit()

	async def save_event(self, *, thread_id: str, seq: int, event: dict[str, Any]) -> None:
		if self._backend == "sqlite":
			await self._save_event_sqlite(thread_id=thread_id, seq=seq, event=event)
			return
		window = self._memory_events.setdefault(thread_id, [])
		window.append({"seq": seq, "event": dict(event)})
		if len(window) > self._event_window_size:
			del window[0 : len(window) - self._event_window_size]

	async def load_events_since(self, *, thread_id: str, last_seq: int) -> list[dict[str, Any]]:
		if self._backend == "sqlite":
			return await self._load_events_since_sqlite(thread_id=thread_id, last_seq=last_seq)
		result: list[dict[str, Any]] = []
		for item in self._memory_events.get(thread_id, []):
			seq = item.get("seq")
			event = item.get("event")
			if isinstance(seq, int) and seq > last_seq and isinstance(event, dict):
				result.append(dict(event))
		return result

	async def _save_event_sqlite(self, *, thread_id: str, seq: int, event: dict[str, Any]) -> None:
		await self._ensure_sqlite_schema()
		async with aiosqlite.connect(self._sqlite_path) as conn:
			await conn.execute(
				"""
				INSERT INTO run_events(thread_id, seq, event_json, updated_at)
				VALUES (?, ?, ?, ?)
				ON CONFLICT(thread_id, seq)
				DO UPDATE SET event_json=excluded.event_json, updated_at=excluded.updated_at
				""",
				(
					thread_id,
					seq,
					json.dumps(event, ensure_ascii=False),
					datetime.now(timezone.utc).isoformat(),
				),
			)
			await conn.execute(
				"""
				DELETE FROM run_events
				WHERE thread_id = ?
				  AND seq NOT IN (
					SELECT seq FROM run_events
					WHERE thread_id = ?
					ORDER BY seq DESC
					LIMIT ?
				  )
				""",
				(thread_id, thread_id, self._event_window_size),
			)
			await conn.commit()

	async def _load_events_since_sqlite(self, *, thread_id: str, last_seq: int) -> list[dict[str, Any]]:
		await self._ensure_sqlite_schema()
		async with aiosqlite.connect(self._sqlite_path) as conn:
			cursor = await conn.execute(
				"""
				SELECT event_json FROM run_events
				WHERE thread_id = ? AND seq > ?
				ORDER BY seq ASC
				""",
				(thread_id, last_seq),
			)
			rows = await cursor.fetchall()
		result: list[dict[str, Any]] = []
		for row in rows:
			try:
				payload = json.loads(row[0])
			except json.JSONDecodeError:
				continue
			if isinstance(payload, dict):
				result.append(payload)
		return result


STORE = InMemoryStore()
RUN_STATE_STORE = RunStateStore()
