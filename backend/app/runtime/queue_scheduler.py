from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import AsyncIterator


@dataclass(slots=True)
class QueueTicket:
    session_id: str
    task_id: str
    queue_position: int


class SessionQueueScheduler:
    def __init__(self) -> None:
        self._locks: dict[str, asyncio.Lock] = {}
        self._waiting_counts: dict[str, int] = {}
        self._current_task: dict[str, str] = {}
        self._cancelled_tasks: set[str] = set()

    def _lock_for(self, session_id: str) -> asyncio.Lock:
        lock = self._locks.get(session_id)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[session_id] = lock
        return lock

    def estimate_queue_position(self, session_id: str) -> int:
        waiting = self._waiting_counts.get(session_id, 0)
        running = 1 if session_id in self._current_task else 0
        return waiting + running

    def request_cancel_current(self, session_id: str) -> bool:
        task_id = self._current_task.get(session_id)
        if not task_id:
            return False
        self._cancelled_tasks.add(task_id)
        return True

    def request_cancel_task(self, task_id: str) -> bool:
        if not task_id:
            return False
        self._cancelled_tasks.add(task_id)
        return True

    def is_cancelled(self, task_id: str) -> bool:
        return task_id in self._cancelled_tasks

    @asynccontextmanager
    async def session_slot(self, *, session_id: str, task_id: str) -> AsyncIterator[QueueTicket]:
        lock = self._lock_for(session_id)
        current_waiting = self._waiting_counts.get(session_id, 0)
        queue_position = current_waiting + (1 if lock.locked() else 0)
        self._waiting_counts[session_id] = current_waiting + 1

        await lock.acquire()
        self._waiting_counts[session_id] = max(self._waiting_counts.get(session_id, 1) - 1, 0)
        self._current_task[session_id] = task_id

        try:
            yield QueueTicket(session_id=session_id, task_id=task_id, queue_position=queue_position)
        finally:
            self._current_task.pop(session_id, None)
            self._cancelled_tasks.discard(task_id)
            lock.release()


QUEUE_SCHEDULER = SessionQueueScheduler()
