from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from sqlalchemy import and_, delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.workspaces.enums import WorkspaceChangeSetState, WorkspaceRunLeaseState
from src.modules.workspaces.filesystem.blob_store import BlobStore, BlobStoreError
from src.modules.workspaces.models import (
    Workspace,
    WorkspaceChangeSet,
    WorkspaceRunLease,
    WorkspaceTask,
    WorkspaceTaskOverlayEntry,
    WorkspaceTaskOverlayStage,
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class WorkspaceTaskExpiry:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        data_dir: Path,
        *,
        now: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._session_factory = session_factory
        self._blob_store = BlobStore(data_dir)
        self._now = now

    async def expire_batch(self, *, limit: int = 64) -> int:
        if limit <= 0:
            raise ValueError("expiry batch limit must be positive")
        now = self._now()
        async with self._session_factory() as session:
            candidates = list(
                (
                    await session.execute(
                        select(WorkspaceTask.id, WorkspaceTask.workspace_id)
                        .where(WorkspaceTask.expires_at <= now)
                        .order_by(WorkspaceTask.expires_at, WorkspaceTask.id)
                        .limit(limit)
                    )
                ).all()
            )

        eligible: list[tuple[UUID, UUID]] = []
        for task_id, workspace_id in candidates:
            async with self._session_factory() as session, session.begin():
                workspace = await session.scalar(
                    select(Workspace).where(Workspace.id == workspace_id).with_for_update()
                )
                if workspace is None:
                    continue
                task = await session.scalar(
                    select(WorkspaceTask)
                    .where(
                        WorkspaceTask.id == task_id,
                        WorkspaceTask.expires_at <= now,
                    )
                    .with_for_update(skip_locked=True)
                )
                if task is None:
                    continue
                if await self._has_protected_state(session, task, now):
                    continue

                # Keep the expired task row as a retry marker until private blob
                # cleanup succeeds. Expired tasks cannot be reopened or staged.
                await session.execute(
                    delete(WorkspaceTaskOverlayEntry).where(
                        WorkspaceTaskOverlayEntry.task_id == task.id
                    )
                )
                await session.execute(
                    delete(WorkspaceTaskOverlayStage).where(
                        WorkspaceTaskOverlayStage.task_id == task.id
                    )
                )
                task.base_snapshot_id = None
                await session.flush()
                eligible.append((task.id, task.workspace_id))

        removed = 0
        for task_id, workspace_id in eligible:
            try:
                self._blob_store.cleanup_prefix(f"workspace-sync/task-overlays/{task_id}")
            except BlobStoreError:
                continue

            async with self._session_factory() as session, session.begin():
                workspace = await session.scalar(
                    select(Workspace).where(Workspace.id == workspace_id).with_for_update()
                )
                if workspace is None:
                    continue
                task = await session.scalar(
                    select(WorkspaceTask)
                    .where(
                        WorkspaceTask.id == task_id,
                        WorkspaceTask.expires_at <= now,
                    )
                    .with_for_update(skip_locked=True)
                )
                if task is None or await self._has_protected_state(session, task, now):
                    continue
                await session.delete(task)
                await session.flush()
                removed += 1
        return removed

    @staticmethod
    async def _has_protected_state(
        session: AsyncSession,
        task: WorkspaceTask,
        now: datetime,
    ) -> bool:
        active_lease = await session.scalar(
            select(WorkspaceRunLease.id)
            .where(
                WorkspaceRunLease.workspace_id == task.workspace_id,
                WorkspaceRunLease.thread_id == task.thread_id,
                WorkspaceRunLease.workspace_binding_version == task.workspace_binding_version,
                WorkspaceRunLease.state.in_(
                    {
                        WorkspaceRunLeaseState.PREPARING,
                        WorkspaceRunLeaseState.ACTIVE,
                        WorkspaceRunLeaseState.STAGING,
                        WorkspaceRunLeaseState.APPLYING,
                        WorkspaceRunLeaseState.RECOVERY_REQUIRED,
                    }
                ),
            )
            .limit(1)
        )
        if active_lease is not None:
            return True
        retained_changeset = await session.scalar(
            select(WorkspaceChangeSet.id)
            .join(
                WorkspaceRunLease,
                WorkspaceRunLease.id == WorkspaceChangeSet.lease_id,
            )
            .where(
                WorkspaceRunLease.workspace_id == task.workspace_id,
                WorkspaceRunLease.thread_id == task.thread_id,
                WorkspaceRunLease.workspace_binding_version == task.workspace_binding_version,
                or_(
                    WorkspaceChangeSet.state.in_(
                        {
                            WorkspaceChangeSetState.STAGING,
                            WorkspaceChangeSetState.APPLYING,
                            WorkspaceChangeSetState.RECOVERY_REQUIRED,
                        }
                    ),
                    and_(
                        WorkspaceChangeSet.state.in_(
                            {
                                WorkspaceChangeSetState.READY,
                                WorkspaceChangeSetState.CONFLICTED,
                            }
                        ),
                        WorkspaceChangeSet.expires_at > now,
                    ),
                ),
            )
            .limit(1)
        )
        return retained_changeset is not None
