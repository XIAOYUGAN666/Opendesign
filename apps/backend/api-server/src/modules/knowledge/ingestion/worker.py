from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.enums import IngestionStage
from src.modules.knowledge.models import KnowledgeIngestionJob

logger = logging.getLogger(__name__)

_NONTERMINAL = (
    IngestionStage.ACCEPTED,
    IngestionStage.STAGED,
    IngestionStage.SOURCE_PREPARED,
    IngestionStage.MINERU_SUBMITTED,
    IngestionStage.MINERU_PROCESSING,
    IngestionStage.ARTIFACTS_SAVED,
    IngestionStage.NORMALIZED,
    IngestionStage.CHUNKED,
    IngestionStage.EMBEDDED,
    IngestionStage.QDRANT_STAGED,
    IngestionStage.COVERAGE_VERIFIED,
)


class PipelinePort(Protocol):
    async def run(self, job_id: UUID) -> None: ...


class KnowledgeWorker:
    def __init__(
        self,
        pipeline: PipelinePort,
        *,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
        concurrency: int = 2,
        recovery_loader: Callable[[], Awaitable[tuple[UUID, ...]]] | None = None,
        deletion_recovery: Callable[[], Awaitable[int]] | None = None,
        shutdown_grace_seconds: float = 10.0,
    ) -> None:
        if concurrency < 1 or shutdown_grace_seconds <= 0:
            raise ValueError("knowledge worker budgets must be positive")
        if session_factory is None and recovery_loader is None:
            raise ValueError("knowledge worker requires authoritative recovery")
        self.pipeline = pipeline
        self.session_factory = session_factory
        self.concurrency = concurrency
        self.recovery_loader = recovery_loader
        self.deletion_recovery = deletion_recovery
        self.shutdown_grace_seconds = shutdown_grace_seconds
        self._queue: asyncio.Queue[UUID | None] = asyncio.Queue()
        self._scheduled: set[UUID] = set()
        self._tasks: tuple[asyncio.Task[None], ...] = ()
        self._accepting = False
        self._schedule_lock = asyncio.Lock()

    async def start(self) -> None:
        if self._accepting:
            return
        if self._tasks:
            raise RuntimeError("knowledge worker cannot restart after stop")
        self._accepting = True
        self._tasks = tuple(
            asyncio.create_task(self._consume(), name=f"knowledge-worker-{index}")
            for index in range(self.concurrency)
        )

    async def enqueue(self, job_id: UUID) -> None:
        async with self._schedule_lock:
            if not self._accepting:
                raise RuntimeError("knowledge worker is not accepting jobs")
            if job_id in self._scheduled:
                return
            self._scheduled.add(job_id)
            await self._queue.put(job_id)

    async def recover_nonterminal(self) -> int:
        if self.deletion_recovery is not None:
            await self.deletion_recovery()
        ids = (
            await self.recovery_loader()
            if self.recovery_loader is not None
            else await self._load_nonterminal_ids()
        )
        unique = tuple(dict.fromkeys(ids))
        for job_id in unique:
            await self.enqueue(job_id)
        return len(unique)

    async def wait_idle(self) -> None:
        await self._queue.join()

    async def stop(self) -> None:
        if not self._tasks:
            self._accepting = False
            return
        self._accepting = False
        try:
            await asyncio.wait_for(self._queue.join(), timeout=self.shutdown_grace_seconds)
        except TimeoutError:
            for task in self._tasks:
                task.cancel()
        else:
            for _ in self._tasks:
                await self._queue.put(None)
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks = ()

    async def _consume(self) -> None:
        while True:
            job_id = await self._queue.get()
            try:
                if job_id is None:
                    return
                try:
                    await self.pipeline.run(job_id)
                except Exception:  # noqa: BLE001 -- pipeline persists safe failure state.
                    logger.error("Knowledge pipeline run failed", extra={"job_id": str(job_id)})
                finally:
                    async with self._schedule_lock:
                        self._scheduled.discard(job_id)
            finally:
                self._queue.task_done()

    async def _load_nonterminal_ids(self) -> tuple[UUID, ...]:
        if self.session_factory is None:
            raise RuntimeError("knowledge worker recovery is unavailable")
        async with self.session_factory() as session:
            rows = (
                await session.scalars(
                    select(KnowledgeIngestionJob.id)
                    .where(KnowledgeIngestionJob.stage.in_(_NONTERMINAL))
                    .order_by(KnowledgeIngestionJob.created_at, KnowledgeIngestionJob.id)
                )
            ).all()
        return tuple(rows)
