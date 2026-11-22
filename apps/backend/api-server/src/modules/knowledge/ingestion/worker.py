from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from itertools import count
from typing import Literal, Protocol
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.enums import IngestionStage
from src.modules.knowledge.models import (
    KnowledgeDeletionJob,
    KnowledgeIngestionJob,
    KnowledgeMutation,
    KnowledgeProfileRebuild,
)

logger = logging.getLogger(__name__)
RecoveryKind = Literal["deletion", "ingestion", "mutation", "profile"]
RecoveryPageLoader = Callable[[RecoveryKind, UUID | None, int], Awaitable[tuple[UUID, ...]]]


@dataclass(frozen=True, slots=True)
class _Work:
    kind: Literal["operation", "deletion", "recovery", "profile"]
    identifier: UUID | None = None
    phase: RecoveryKind = "deletion"
    cursor: UUID | None = None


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


class RevisionPublisherPort(Protocol):
    async def run_revision(self, operation_id: UUID) -> None: ...

    async def run_metadata(self, operation_id: UUID) -> None: ...

    async def run_rollback(self, operation_id: UUID) -> None: ...


class KnowledgeWorker:
    def __init__(
        self,
        pipeline: PipelinePort,
        *,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
        concurrency: int = 2,
        recovery_page_loader: RecoveryPageLoader | None = None,
        deletion_runner: Callable[[UUID], Awaitable[object]] | None = None,
        shutdown_grace_seconds: float = 10.0,
        revision_publisher: RevisionPublisherPort | None = None,
        document_batch_runner: Callable[[UUID], Awaitable[None]] | None = None,
        profile_runner: Callable[[UUID], Awaitable[None]] | None = None,
        cleanup_runner: Callable[[], Awaitable[None]] | None = None,
        library_runner: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        if concurrency < 1 or shutdown_grace_seconds <= 0:
            raise ValueError("knowledge worker budgets must be positive")
        if session_factory is None and recovery_page_loader is None:
            raise ValueError("knowledge worker requires authoritative recovery")
        self.pipeline = pipeline
        self.revision_publisher = revision_publisher
        self.document_batch_runner = document_batch_runner
        self.profile_runner = profile_runner
        self.cleanup_runner = cleanup_runner
        self.library_runner = library_runner
        self.session_factory = session_factory
        self.concurrency = concurrency
        self.recovery_page_loader = recovery_page_loader
        self.deletion_runner = deletion_runner
        self.shutdown_grace_seconds = shutdown_grace_seconds
        self._queue: asyncio.PriorityQueue[tuple[int, int, _Work | None]] = asyncio.PriorityQueue()
        self._sequence = count()
        self._scheduled: set[_Work] = set()
        self._reschedule_requested: set[_Work] = set()
        self._tasks: tuple[asyncio.Task[None], ...] = ()
        self._publication_monitor: asyncio.Task[None] | None = None
        self._accepting = False
        self._stopped = False
        self._recovering = False
        self._schedule_lock = asyncio.Lock()

    async def start(self) -> None:
        if self._accepting:
            return
        if self._tasks or self._stopped:
            raise RuntimeError("knowledge worker cannot restart after stop")
        self._accepting = True
        self._tasks = tuple(
            asyncio.create_task(self._consume(), name=f"knowledge-worker-{index}")
            for index in range(self.concurrency)
        )
        if self.cleanup_runner is not None or self.library_runner is not None:
            self._publication_monitor = asyncio.create_task(
                self._monitor_publications(), name="knowledge-publications"
            )

    async def _monitor_publications(self) -> None:
        while self._accepting:
            await asyncio.sleep(5)
            await self._cleanup_projection()
            if self.library_runner is not None:
                try:
                    await self.library_runner()
                except Exception:  # noqa: BLE001 -- unprocessed compilation events remain pending.
                    logger.error("Knowledge library compilation will be retried")

    async def enqueue(self, job_id: UUID) -> None:
        await self._schedule(_Work("operation", job_id))

    async def enqueue_deletion(self, job_id: UUID) -> None:
        await self._schedule(_Work("deletion", job_id))

    async def enqueue_profile(self, job_id: UUID) -> None:
        await self._schedule(_Work("profile", job_id))

    async def _schedule(self, work: _Work, *, internal: bool = False) -> None:
        async with self._schedule_lock:
            if self._stopped or (not self._accepting and not internal):
                raise RuntimeError("knowledge worker is not accepting jobs")
            if work in self._scheduled:
                if work.kind in {"operation", "deletion"}:
                    self._reschedule_requested.add(work)
                return
            self._scheduled.add(work)
            self._queue.put_nowait(
                (10 if work.kind in {"operation", "profile"} else 0, next(self._sequence), work)
            )

    async def recover_nonterminal(self) -> int:
        async with self._schedule_lock:
            if not self._accepting:
                raise RuntimeError("knowledge worker is not accepting jobs")
            if self._recovering:
                return 0
            self._recovering = True
        await self._schedule(_Work("recovery"))
        # Recovery executes asynchronously; no jobs have been scanned here.
        return 0

    async def _recover_page(self, work: _Work) -> None:
        limit = 128
        loader = self.recovery_page_loader or self._load_recovery_page
        ids = await loader(work.phase, work.cursor, limit)
        if (
            len(ids) > limit
            or tuple(sorted(set(ids))) != ids
            or (work.cursor is not None and any(identifier <= work.cursor for identifier in ids))
        ):
            raise RuntimeError("invalid knowledge recovery page")
        for identifier in ids:
            kind: Literal["deletion", "profile", "operation"] = (
                work.phase if work.phase in ("deletion", "profile") else "operation"
            )
            await self._schedule(
                _Work(kind, identifier),
                internal=True,
            )
        if len(ids) == limit:
            await self._schedule(_Work("recovery", phase=work.phase, cursor=ids[-1]), internal=True)
        elif work.phase in ("deletion", "ingestion"):
            phase: RecoveryKind = "ingestion" if work.phase == "deletion" else "mutation"
            await self._schedule(_Work("recovery", phase=phase), internal=True)
        elif work.phase == "mutation" and self.profile_runner is not None:
            await self._schedule(_Work("recovery", phase="profile"), internal=True)
        else:
            self._recovering = False
            await self._cleanup_projection()

    async def _cleanup_projection(self) -> None:
        if self.cleanup_runner is not None:
            try:
                await self.cleanup_runner()
            except Exception:  # noqa: BLE001 -- pending cleanup remains journaled for recovery.
                logger.error("Knowledge projection cleanup will be retried")

    async def wait_idle(self) -> None:
        await self._queue.join()

    async def stop(self) -> None:
        if not self._tasks:
            self._accepting = False
            self._stopped = True
            return
        self._accepting = False
        if self._publication_monitor is not None:
            self._publication_monitor.cancel()
            await asyncio.gather(self._publication_monitor, return_exceptions=True)
            self._publication_monitor = None
        try:
            await asyncio.wait_for(self._queue.join(), timeout=self.shutdown_grace_seconds)
        except TimeoutError:
            for task in self._tasks:
                task.cancel()
        else:
            for _ in (task for task in self._tasks if not task.done()):
                self._queue.put_nowait((100, next(self._sequence), None))
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks = ()
        self._stopped = True

    async def _consume(self) -> None:
        while True:
            _, _, work = await self._queue.get()
            cleanup_after = work is not None and work.kind != "recovery"
            released = False
            try:
                if work is None:
                    return
                if work.kind == "recovery":
                    try:
                        await self._recover_page(work)
                    except Exception:  # noqa: BLE001 -- durable scan can retry without leaking database details.
                        self._recovering = False
                        logger.error("Knowledge recovery scan failed")
                    continue
                if work.kind == "deletion":
                    if self.deletion_runner is None:
                        logger.error("Knowledge deletion recovery unavailable")
                    else:
                        try:
                            assert work.identifier is not None
                            await self.deletion_runner(work.identifier)
                        except Exception:  # noqa: BLE001 -- the deletion owner persists its safe journal outcome.
                            logger.error("Knowledge deletion recovery failed")
                    async with self._schedule_lock:
                        self._scheduled.discard(work)
                        notified = work in self._reschedule_requested
                        self._reschedule_requested.discard(work)
                        released = True
                    if notified and self._accepting:
                        await self._schedule(work)
                    continue
                if work.kind == "profile":
                    if self.profile_runner is not None and work.identifier is not None:
                        try:
                            await self.profile_runner(work.identifier)
                        except Exception:  # noqa: BLE001 -- durable recovery resumes a pending rebuild.
                            logger.error("Knowledge profile rebuild interrupted")
                    continue
                job_id = work.identifier
                assert job_id is not None
                generation = await self._current_generation(job_id)
                try:
                    if await self._is_mutation(job_id):
                        scope, action = await self._mutation_intent(job_id)
                        if self.revision_publisher is None:
                            raise RuntimeError("knowledge mutation writer unavailable")
                        if scope == "chunk_revision":
                            await self.revision_publisher.run_revision(job_id)
                        elif scope == "document_patch" or (
                            scope == "document_batch" and action in {"enable", "disable"}
                        ):
                            await self.revision_publisher.run_metadata(job_id)
                        elif scope == "generation_rollback":
                            await self.revision_publisher.run_rollback(job_id)
                        elif scope == "document_batch" and self.document_batch_runner is not None:
                            await self.document_batch_runner(job_id)
                    else:
                        await self.pipeline.run(job_id)
                except Exception:  # noqa: BLE001 -- pipeline persists safe failure state.
                    logger.error("Knowledge pipeline run failed", extra={"job_id": str(job_id)})
                finally:
                    async with self._schedule_lock:
                        self._scheduled.discard(work)
                        notified = work in self._reschedule_requested
                        self._reschedule_requested.discard(work)
                        released = True
                    latest = await self._current_generation(job_id)
                    if (
                        latest is not None
                        and (notified or (generation is not None and latest != generation))
                        and self._accepting
                    ):
                        await self.enqueue(job_id)
            finally:
                if work is not None and not released:
                    self._scheduled.discard(work)
                    self._reschedule_requested.discard(work)
                try:
                    if cleanup_after:
                        await self._cleanup_projection()
                finally:
                    self._queue.task_done()

    async def _load_recovery_page(
        self, kind: RecoveryKind, cursor: UUID | None, limit: int
    ) -> tuple[UUID, ...]:
        if self.session_factory is None:
            raise RuntimeError("knowledge worker recovery is unavailable")
        async with self.session_factory() as session:
            model: type[KnowledgeDeletionJob | KnowledgeIngestionJob | KnowledgeMutation]
            if kind == "deletion":
                model = KnowledgeDeletionJob
                query = select(model.id).where(model.state.in_(("deleting", "delete_failed")))
            elif kind == "ingestion":
                model = KnowledgeIngestionJob
                query = select(model.id).where(model.stage.in_(_NONTERMINAL))
            elif kind == "profile":
                profile = KnowledgeProfileRebuild
                query = select(profile.id).where(profile.state.in_(("queued", "running")))
                if cursor is not None:
                    query = query.where(profile.id > cursor)
                return tuple(await session.scalars(query.order_by(profile.id).limit(limit)))
            elif self.revision_publisher is not None:
                model = KnowledgeMutation
                query = select(model.id).where(
                    or_(
                        and_(
                            KnowledgeMutation.state.in_(("queued", "running")),
                            KnowledgeMutation.command_json["scope"].as_string() != "catalog_remove",
                        ),
                        and_(
                            KnowledgeMutation.state.in_(("applied", "partial")),
                            KnowledgeMutation.command_json["scope"]
                            .as_string()
                            .in_(("chunk_revision", "document_patch", "document_batch")),
                            KnowledgeMutation.result_json["checkpoint"]["publication_receipt"][
                                "generation_id"
                            ]
                            .as_string()
                            .is_not(None),
                            KnowledgeMutation.result_json["cacheCleanupComplete"]
                            .as_boolean()
                            .is_not(True),
                        ),
                    )
                )
            else:
                return ()
            if cursor is not None:
                query = query.where(model.id > cursor)
            return tuple(await session.scalars(query.order_by(model.id).limit(limit)))

    async def _is_mutation(self, job_id: UUID) -> bool:
        if self.session_factory is None:
            return False
        async with self.session_factory() as session:
            return await session.get(KnowledgeMutation, job_id) is not None

    async def _mutation_intent(self, job_id: UUID) -> tuple[str | None, str | None]:
        assert self.session_factory is not None
        async with self.session_factory() as session:
            operation = await session.get(KnowledgeMutation, job_id)
            if operation is None:
                return None, None
            return operation.command_json.get("scope"), operation.command_json.get("action")

    async def _current_generation(self, job_id: UUID) -> UUID | None:
        if self.session_factory is None:
            return None
        try:
            async with self.session_factory() as session:
                row = await session.get(KnowledgeIngestionJob, job_id)
                return row.generation if row is not None and row.stage in _NONTERMINAL else None
        except Exception:  # noqa: BLE001 - readiness check cannot leak DB details or kill the worker.
            logger.error("Knowledge worker generation check unavailable")
            return None
