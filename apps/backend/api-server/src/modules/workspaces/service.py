from __future__ import annotations

import asyncio
import io
import json
from collections.abc import AsyncIterable, Callable
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from uuid import UUID, uuid4
from zipfile import ZIP_STORED, ZipFile

from sqlalchemy import Select, and_, delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.common.exceptions import (
    WorkspaceApplyRecoveryRequired,
    WorkspaceArchived,
    WorkspaceBindingChanged,
    WorkspaceBusy,
    WorkspaceChangeContentInvalid,
    WorkspaceChangeOperationNotFound,
    WorkspaceChangeSetInvalid,
    WorkspaceChangeSetNotFound,
    WorkspaceIntentConsumed,
    WorkspaceIntentExpired,
    WorkspaceKindMismatch,
    WorkspaceNotFound,
    WorkspaceRootAlreadyBound,
    WorkspaceRunLeaseNotFound,
    WorkspaceRunLeaseStale,
    WorkspaceRunLeaseStateMismatch,
    WorkspaceRunLeaseTerminal,
    WorkspaceSnapshotEntryNotFound,
    WorkspaceSnapshotNotFound,
    WorkspaceSyncConflict,
    WorkspaceTaskExpired,
    WorkspaceTaskNotFound,
    WorkspaceTaskOverlayStageNotFound,
    WorkspaceTaskStageConflict,
    WorkspaceTaskVersionMismatch,
    WorkspaceUnavailable,
)
from src.modules.workspaces.enums import (
    WorkspaceApplyJournalState,
    WorkspaceApplyJournalStepState,
    WorkspaceBindingStatus,
    WorkspaceChangeKind,
    WorkspaceChangeSetState,
    WorkspaceKind,
    WorkspaceRunLeaseState,
    WorkspaceSnapshotState,
    WorkspaceStatus,
    WorkspaceTaskOverlayStageState,
)
from src.modules.workspaces.filesystem.apply_journal import (
    ApplyOperation,
    WorkspaceApplyError,
    WorkspaceApplyExecutor,
)
from src.modules.workspaces.filesystem.blob_store import BlobStore, BlobStoreError
from src.modules.workspaces.filesystem.changeset import (
    SnapshotFile,
    WorkspaceChangeSpec,
    revalidate_workspace_changes,
    validate_changeset_operations,
)
from src.modules.workspaces.filesystem.changeset import (
    WorkspaceChangeSetInvalid as WorkspaceChangeSetMetadataInvalid,
)
from src.modules.workspaces.filesystem.limits import WorkspaceLimits
from src.modules.workspaces.filesystem.path_policy import WorkspacePathPolicy
from src.modules.workspaces.filesystem.snapshot import (
    WorkspaceSnapshotCapture,
    WorkspaceSnapshotCapturer,
    WorkspaceSnapshotChanged,
)
from src.modules.workspaces.filesystem.task_overlay import (
    TaskOverlayEntrySpec,
    TaskOverlayError,
    compose_task_overlay,
)
from src.modules.workspaces.filesystem.write_lock import workspace_file_operation_lock
from src.modules.workspaces.models import (
    Workspace,
    WorkspaceApplyJournal,
    WorkspaceApplyJournalStep,
    WorkspaceBinding,
    WorkspaceChange,
    WorkspaceChangeSet,
    WorkspaceFolderIntent,
    WorkspaceRunLease,
    WorkspaceSnapshot,
    WorkspaceSnapshotEntry,
    WorkspaceTask,
    WorkspaceTaskOverlayEntry,
    WorkspaceTaskOverlayStage,
    WorkspaceTaskOverlayStageOperation,
)
from src.modules.workspaces.schemas import (
    RuntimeBindingView,
    WorkspaceBindingView,
    WorkspaceCreate,
    WorkspaceDisplayView,
    WorkspaceFolderIntentSummary,
    WorkspacePatch,
    WorkspaceRelink,
    WorkspaceView,
)
from src.modules.workspaces.sync_schemas import (
    WorkspaceChangeAdd,
    WorkspaceChangeDelete,
    WorkspaceChangeModify,
    WorkspaceChangeOperation,
    WorkspaceChangeSetCreate,
    WorkspaceChangeSetOperationView,
    WorkspaceChangeSetView,
    WorkspaceRunLeaseAcquire,
    WorkspaceRunLeaseHeartbeat,
    WorkspaceRunLeaseView,
    WorkspaceSnapshotEntryCollection,
    WorkspaceSnapshotEntryView,
    WorkspaceSnapshotView,
    WorkspaceTaskCommit,
    WorkspaceTaskDraftAbandon,
    WorkspaceTaskDraftAbandonView,
    WorkspaceTaskDraftReference,
    WorkspaceTaskDraftView,
    WorkspaceTaskFileCollection,
    WorkspaceTaskFileEntryView,
    WorkspaceTaskOpen,
    WorkspaceTaskOverlayStageCreate,
    WorkspaceTaskOverlayStageOperationView,
    WorkspaceTaskOverlayStageView,
    WorkspaceTaskRefresh,
    WorkspaceTaskView,
    WorkspaceUnresolvedLeaseView,
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


_LEASE_HEARTBEAT_DEADLINE = timedelta(seconds=90)
_UNRESOLVED_LEASE_PAGE_SIZE = 64
_CHANGESET_RETENTION = timedelta(days=7)
_WORKSPACE_TASK_RETENTION = timedelta(days=7)
_TERMINAL_LEASE_STATES = frozenset(
    {WorkspaceRunLeaseState.COMPLETED, WorkspaceRunLeaseState.ABORTED}
)


async def _run_blocking_file_operation[T](
    operation: Callable[..., T],
    *args: object,
    **kwargs: object,
) -> T:
    task = asyncio.create_task(asyncio.to_thread(operation, *args, **kwargs))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        await asyncio.gather(task, return_exceptions=True)
        raise


def is_workspace_intent_expired(expires_at: datetime, now: datetime) -> bool:
    return expires_at <= now


def _workspace_directory_is_available(path: Path) -> bool:
    try:
        return path.is_dir()
    except OSError:
        return False


class WorkspaceService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        data_dir: Path,
        path_policy: WorkspacePathPolicy | None = None,
        workspace_intent_ttl: timedelta = timedelta(seconds=300),
        now: Callable[[], datetime] = _utc_now,
        workspace_availability_probe: Callable[[Path], bool] = _workspace_directory_is_available,
        snapshot_capturer: WorkspaceSnapshotCapturer | None = None,
        apply_executor: WorkspaceApplyExecutor | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._data_dir = data_dir
        self._path_policy = path_policy or WorkspacePathPolicy()
        self._workspace_intent_ttl = workspace_intent_ttl
        self._now = now
        self._workspace_availability_probe = workspace_availability_probe
        self._snapshot_capturer = snapshot_capturer or WorkspaceSnapshotCapturer(
            BlobStore(data_dir)
        )
        self._apply_executor = apply_executor or WorkspaceApplyExecutor()

    async def open_workspace_task(
        self,
        workspace_id: UUID,
        request: WorkspaceTaskOpen,
    ) -> WorkspaceTaskView:
        now = self._now()
        async with self._session_factory() as session, session.begin():
            workspace, binding = await self._get_workspace_and_binding(
                session, workspace_id, for_update=True
            )
            await self._require_current_active_binding(
                session,
                workspace,
                binding,
                request.workspace_binding_version,
            )
            task = await session.scalar(
                select(WorkspaceTask)
                .where(
                    WorkspaceTask.workspace_id == workspace.id,
                    WorkspaceTask.thread_id == request.thread_id,
                    WorkspaceTask.workspace_binding_version == binding.binding_version,
                )
                .with_for_update()
            )
            if task is None:
                task = WorkspaceTask(
                    id=uuid4(),
                    workspace_id=workspace.id,
                    workspace_binding_id=binding.id,
                    workspace_binding_version=binding.binding_version,
                    thread_id=request.thread_id,
                    base_snapshot_id=None,
                    overlay_version=0,
                    last_activity_at=now,
                    expires_at=now + _WORKSPACE_TASK_RETENTION,
                    created_at=now,
                    updated_at=now,
                )
                session.add(task)
                await session.flush()
            else:
                if task.expires_at <= now:
                    raise WorkspaceTaskExpired()
                task.last_activity_at = now
                task.expires_at = now + _WORKSPACE_TASK_RETENTION
                await session.flush()
            return self._to_workspace_task_view(task)

    async def get_workspace_task(self, task_id: UUID) -> WorkspaceTaskView:
        now = self._now()
        async with self._session_factory() as session, session.begin():
            task, workspace, binding = await self._lock_workspace_task(session, task_id)
            if (
                task.workspace_binding_id != binding.id
                or task.workspace_binding_version != binding.binding_version
            ):
                raise WorkspaceBindingChanged()
            await self._require_current_active_binding(
                session, workspace, binding, task.workspace_binding_version
            )
            if task.expires_at <= now:
                raise WorkspaceTaskExpired()
            snapshot: WorkspaceSnapshot | None = None
            if task.base_snapshot_id is not None:
                snapshot = await session.scalar(
                    select(WorkspaceSnapshot).where(
                        WorkspaceSnapshot.id == task.base_snapshot_id,
                        WorkspaceSnapshot.workspace_id == task.workspace_id,
                        WorkspaceSnapshot.workspace_binding_id == task.workspace_binding_id,
                        WorkspaceSnapshot.workspace_binding_version
                        == task.workspace_binding_version,
                        WorkspaceSnapshot.state == WorkspaceSnapshotState.COMMITTED,
                    )
                )
                if snapshot is None:
                    raise WorkspaceSnapshotNotFound()
            task.last_activity_at = now
            task.expires_at = now + _WORKSPACE_TASK_RETENTION
            await session.flush()
            return self._to_workspace_task_view(task, snapshot)

    async def get_workspace_task_draft(
        self,
        task_id: UUID,
        logical_run_id: UUID,
        interrupt_id: str,
    ) -> WorkspaceTaskDraftView:
        now = self._now()
        async with self._session_factory() as session, session.begin():
            task, workspace, binding = await self._lock_workspace_task(session, task_id)
            await self._validate_workspace_task(session, task, workspace, binding, now)
            reference = WorkspaceTaskDraftReference(
                task_id=task_id,
                logical_run_id=logical_run_id,
                interrupt_id=interrupt_id,
                overlay_version=task.overlay_version,
            )
            await self._validate_task_draft(session, task, reference)
            return WorkspaceTaskDraftView(**reference.model_dump(), state="sealed")

    async def abandon_workspace_task_draft(
        self,
        task_id: UUID,
        request: WorkspaceTaskDraftAbandon,
    ) -> WorkspaceTaskDraftAbandonView:
        async with self._session_factory() as session, session.begin():
            task, workspace, binding = await self._lock_workspace_task(session, task_id)
            await self._validate_workspace_task(session, task, workspace, binding, self._now())
            stage = await session.scalar(
                select(WorkspaceTaskOverlayStage)
                .where(
                    WorkspaceTaskOverlayStage.task_id == task.id,
                    WorkspaceTaskOverlayStage.logical_run_id == request.logical_run_id,
                    WorkspaceTaskOverlayStage.interrupt_id == request.interrupt_id,
                    WorkspaceTaskOverlayStage.expected_overlay_version
                    == request.expected_overlay_version - 1,
                )
                .with_for_update()
            )
            if stage is None:
                raise WorkspaceTaskOverlayStageNotFound()
            exact_lease = await session.scalar(
                select(WorkspaceRunLease)
                .where(WorkspaceRunLease.id == stage.lease_id)
                .with_for_update()
            )
            if (
                exact_lease is None
                or exact_lease.workspace_id != task.workspace_id
                or exact_lease.thread_id != task.thread_id
                or exact_lease.workspace_binding_id != task.workspace_binding_id
                or exact_lease.workspace_binding_version != task.workspace_binding_version
            ):
                raise WorkspaceRunLeaseStateMismatch()
            if stage.state == WorkspaceTaskOverlayStageState.ABANDONED:
                if stage.abandoned_blob_keys is None:
                    raise WorkspaceTaskStageConflict()
                cleanup_keys = self._validate_abandoned_blob_keys(
                    task.id, stage.abandoned_blob_keys
                )
            else:
                if task.overlay_version != request.expected_overlay_version:
                    raise WorkspaceTaskVersionMismatch()
                if stage.state != WorkspaceTaskOverlayStageState.SEALED:
                    raise WorkspaceTaskStageConflict()
                stages = tuple(
                    (
                        await session.scalars(
                            select(WorkspaceTaskOverlayStage)
                            .where(
                                WorkspaceTaskOverlayStage.task_id == task.id,
                                WorkspaceTaskOverlayStage.state
                                != WorkspaceTaskOverlayStageState.ABANDONED,
                            )
                            .with_for_update()
                        )
                    ).all()
                )
                if any(
                    item.state != WorkspaceTaskOverlayStageState.SEALED
                    or item.expected_overlay_version >= task.overlay_version
                    for item in stages
                ):
                    raise WorkspaceTaskStageConflict()
                leases = tuple(
                    (
                        await session.scalars(
                            select(WorkspaceRunLease)
                            .where(
                                WorkspaceRunLease.workspace_id == task.workspace_id,
                                WorkspaceRunLease.thread_id == task.thread_id,
                                WorkspaceRunLease.workspace_binding_id == task.workspace_binding_id,
                                WorkspaceRunLease.workspace_binding_version
                                == task.workspace_binding_version,
                            )
                            .with_for_update()
                        )
                    ).all()
                )
                lease_ids = {lease.id for lease in leases}
                if any(item.lease_id not in lease_ids for item in stages) or any(
                    lease.state
                    not in {
                        WorkspaceRunLeaseState.INTERRUPTED,
                        WorkspaceRunLeaseState.ABORTED,
                        WorkspaceRunLeaseState.COMPLETED,
                    }
                    for lease in leases
                ):
                    raise WorkspaceRunLeaseStateMismatch()
                changesets = tuple(
                    (
                        await session.scalars(
                            select(WorkspaceChangeSet)
                            .where(
                                WorkspaceChangeSet.lease_id.in_([lease.id for lease in leases]),
                            )
                            .with_for_update()
                        )
                    ).all()
                )
                if any(
                    changeset.state
                    not in {
                        WorkspaceChangeSetState.APPLIED,
                        WorkspaceChangeSetState.ABANDONED,
                        WorkspaceChangeSetState.EXPIRED,
                    }
                    or changeset.lease_id == exact_lease.id
                    for changeset in changesets
                ):
                    raise WorkspaceTaskStageConflict()
                entries = await self._task_overlay_entries(session, task.id, for_update=True)
                cleanup_keys = self._validate_abandoned_blob_keys(
                    task.id,
                    sorted({entry.blob_key for entry in entries if entry.blob_key is not None}),
                )
                if exact_lease.state == WorkspaceRunLeaseState.INTERRUPTED:
                    exact_lease.state = WorkspaceRunLeaseState.ABORTED
                    exact_lease.heartbeat_deadline = None
                for item in stages:
                    item.state = WorkspaceTaskOverlayStageState.ABANDONED
                # NULL is not a receipt. Only the exact requested stage gets even an empty list.
                stage.abandoned_blob_keys = list(cleanup_keys)
                await session.execute(
                    delete(WorkspaceTaskOverlayEntry).where(
                        WorkspaceTaskOverlayEntry.task_id == task.id,
                    )
                )
                task.overlay_version += 1
                task.last_activity_at = self._now()
                # Preserve the existing task expiry; retries cannot renew terminal facts forever.
                await session.flush()

        cleanup_complete = True
        for key in cleanup_keys:
            try:
                self._snapshot_capturer.blob_store.delete(key)
            except BlobStoreError:
                cleanup_complete = False
        return WorkspaceTaskDraftAbandonView(
            task_id=task_id,
            logical_run_id=request.logical_run_id,
            interrupt_id=request.interrupt_id,
            overlay_version=request.expected_overlay_version,
            cleanup_complete=cleanup_complete,
        )

    @staticmethod
    def _validate_abandoned_blob_keys(task_id: UUID, keys: list[str]) -> tuple[str, ...]:
        if len(keys) > WorkspaceLimits().max_files:
            raise WorkspaceTaskStageConflict()
        validated: list[str] = []
        for key in keys:
            try:
                operation_id = UUID(key.rsplit("/", 1)[-1].removesuffix(".blob"))
            except (ValueError, AttributeError) as error:
                raise WorkspaceTaskStageConflict() from error
            if key != BlobStore.task_overlay_entry_key(task_id, operation_id):
                raise WorkspaceTaskStageConflict()
            validated.append(key)
        return tuple(validated)

    async def refresh_workspace_task(
        self,
        task_id: UUID,
        request: WorkspaceTaskRefresh,
    ) -> WorkspaceTaskView:
        async with self._session_factory() as session:
            task = await session.scalar(select(WorkspaceTask).where(WorkspaceTask.id == task_id))
            lease = await session.scalar(
                select(WorkspaceRunLease).where(WorkspaceRunLease.id == request.lease_id)
            )
            if task is None:
                raise WorkspaceTaskNotFound()
            if lease is None or lease.workspace_id != task.workspace_id:
                raise WorkspaceRunLeaseNotFound()
            if (
                lease.thread_id != task.thread_id
                or lease.workspace_binding_id != task.workspace_binding_id
                or lease.workspace_binding_version != task.workspace_binding_version
                or lease.state
                not in {WorkspaceRunLeaseState.PREPARING, WorkspaceRunLeaseState.ACTIVE}
            ):
                raise WorkspaceRunLeaseStateMismatch()
            workspace_id = task.workspace_id

        snapshot = await self.capture_workspace_snapshot(workspace_id, request.lease_id)
        now = self._now()
        async with self._session_factory() as session, session.begin():
            task, workspace, binding = await self._lock_workspace_task(session, task_id)
            if (
                task.expires_at <= now
                or task.workspace_binding_id != binding.id
                or task.workspace_binding_version != binding.binding_version
                or task.workspace_id != workspace.id
            ):
                raise (
                    WorkspaceTaskExpired() if task.expires_at <= now else WorkspaceBindingChanged()
                )
            current_lease = await session.scalar(
                select(WorkspaceRunLease).where(WorkspaceRunLease.id == request.lease_id)
            )
            if (
                current_lease is None
                or current_lease.thread_id != task.thread_id
                or current_lease.workspace_id != task.workspace_id
                or current_lease.workspace_binding_id != task.workspace_binding_id
                or current_lease.workspace_binding_version != task.workspace_binding_version
                or current_lease.snapshot_id != snapshot.id
            ):
                raise WorkspaceRunLeaseStateMismatch()
            overlay_entries = await self._task_overlay_entries(session, task.id, for_update=True)
            if overlay_entries:
                snapshot_files = await self._snapshot_files(session, snapshot.id)
                snapshot_by_path = {entry.relative_path: entry for entry in snapshot_files}
                snapshot_by_casefold = {
                    entry.casefolded_path_key: entry for entry in snapshot_files
                }
                overlay_specs = tuple(
                    WorkspaceChangeSpec(
                        kind=WorkspaceChangeKind(entry.change_kind),
                        relative_path=entry.relative_path,
                        baseline_sha256=entry.baseline_sha256,
                        result_sha256=entry.result_sha256,
                        size_bytes=entry.result_size_bytes,
                    )
                    for entry in overlay_entries
                )
                baseline_conflict = False
                for entry in overlay_entries:
                    current = snapshot_by_path.get(entry.relative_path)
                    folded = snapshot_by_casefold.get(entry.casefolded_path_key)
                    if entry.change_kind == WorkspaceChangeKind.ADD:
                        baseline_conflict |= current is not None or folded is not None
                    else:
                        baseline_conflict |= (
                            current is None or current.sha256 != entry.baseline_sha256
                        )
                async with workspace_file_operation_lock(session, task.workspace_id):
                    filesystem_conflict = bool(
                        await _run_blocking_file_operation(
                            revalidate_workspace_changes,
                            Path(binding.canonical_root_private),
                            overlay_specs,
                            snapshot_files,
                        )
                    )
                if baseline_conflict or filesystem_conflict:
                    raise WorkspaceSyncConflict()
            task.base_snapshot_id = snapshot.id
            task.last_activity_at = now
            task.expires_at = now + _WORKSPACE_TASK_RETENTION
            await session.flush()
            return self._to_workspace_task_view(task, snapshot)

    async def stage_task_overlay(
        self,
        task_id: UUID,
        request: WorkspaceTaskOverlayStageCreate,
    ) -> WorkspaceTaskOverlayStageView:
        request_specs = tuple(
            self._request_change_spec(operation) for operation in request.operations
        )
        request_body = json.dumps(
            request.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        body_sha256 = sha256(request_body).hexdigest()
        interrupt_key = request.interrupt_id or ""
        now = self._now()
        async with self._session_factory() as session, session.begin():
            task, workspace, binding = await self._lock_workspace_task(session, task_id)
            if task is None:
                raise WorkspaceTaskNotFound()
            await self._validate_workspace_task(session, task, workspace, binding, now)
            existing = await session.scalar(
                select(WorkspaceTaskOverlayStage)
                .where(
                    WorkspaceTaskOverlayStage.task_id == task.id,
                    WorkspaceTaskOverlayStage.logical_run_id == request.logical_run_id,
                    WorkspaceTaskOverlayStage.interrupt_key == interrupt_key,
                    WorkspaceTaskOverlayStage.expected_overlay_version
                    == request.expected_overlay_version,
                )
                .with_for_update()
            )
            if existing is not None:
                if (
                    existing.body_sha256 != body_sha256
                    or existing.state == WorkspaceTaskOverlayStageState.ABANDONED
                ):
                    raise WorkspaceTaskStageConflict()
                operations = await self._task_overlay_stage_operations(session, existing.id)
                return self._to_task_overlay_stage_view(existing, operations)
            lease = await session.scalar(
                select(WorkspaceRunLease)
                .where(WorkspaceRunLease.id == request.lease_id)
                .with_for_update()
            )
            if (
                lease is None
                or lease.workspace_id != task.workspace_id
                or lease.thread_id != task.thread_id
                or lease.workspace_binding_id != task.workspace_binding_id
                or lease.workspace_binding_version != task.workspace_binding_version
                or lease.state != WorkspaceRunLeaseState.ACTIVE
            ):
                raise WorkspaceRunLeaseStateMismatch()
            if request.expected_overlay_version != task.overlay_version:
                raise WorkspaceTaskVersionMismatch()
            if task.base_snapshot_id is None:
                raise WorkspaceSnapshotNotFound()
            snapshot = await self._task_base_snapshot(session, task)
            base_files = await self._snapshot_files(session, snapshot.id)
            previous_rows = await self._task_overlay_entries(session, task.id)
            previous_specs = tuple(self._task_overlay_entry_spec(row) for row in previous_rows)
            placeholder_keys = {
                operation.relative_path: "pending"
                for operation in request_specs
                if operation.kind != WorkspaceChangeKind.DELETE
            }
            try:
                compose_task_overlay(
                    base_files,
                    previous_specs,
                    request_specs,
                    staged_blob_keys=placeholder_keys,
                )
            except TaskOverlayError as error:
                raise WorkspaceChangeSetInvalid() from error

            stage = WorkspaceTaskOverlayStage(
                id=uuid4(),
                task_id=task.id,
                lease_id=lease.id,
                expected_overlay_version=request.expected_overlay_version,
                logical_run_id=request.logical_run_id,
                interrupt_id=request.interrupt_id,
                interrupt_key=interrupt_key,
                body_sha256=body_sha256,
                state=WorkspaceTaskOverlayStageState.STAGING,
            )
            session.add(stage)
            await session.flush()
            operations = tuple(
                WorkspaceTaskOverlayStageOperation(
                    id=uuid4(),
                    stage_id=stage.id,
                    ordinal=ordinal,
                    client_operation_id=request_operation.client_operation_id,
                    kind=spec.kind,
                    relative_path=spec.relative_path,
                    casefolded_path_key=spec.casefolded_path_key,
                    baseline_sha256=spec.baseline_sha256,
                    result_sha256=spec.result_sha256,
                    result_size_bytes=spec.size_bytes,
                )
                for ordinal, (request_operation, spec) in enumerate(
                    zip(request.operations, request_specs, strict=True)
                )
            )
            session.add_all(operations)
            task.last_activity_at = now
            task.expires_at = now + _WORKSPACE_TASK_RETENTION
            await session.flush()
            return self._to_task_overlay_stage_view(stage, operations)

    async def upload_task_overlay_content(
        self,
        task_id: UUID,
        stage_id: UUID,
        operation_id: UUID,
        chunks: AsyncIterable[bytes],
        content_length: int,
    ) -> WorkspaceTaskOverlayStageView:
        async with self._session_factory() as session:
            task = await session.scalar(select(WorkspaceTask).where(WorkspaceTask.id == task_id))
            stage = await session.scalar(
                select(WorkspaceTaskOverlayStage).where(
                    WorkspaceTaskOverlayStage.id == stage_id,
                    WorkspaceTaskOverlayStage.task_id == task_id,
                )
            )
            operation = await session.scalar(
                select(WorkspaceTaskOverlayStageOperation).where(
                    WorkspaceTaskOverlayStageOperation.id == operation_id,
                    WorkspaceTaskOverlayStageOperation.stage_id == stage_id,
                )
            )
            if task is None:
                raise WorkspaceTaskNotFound()
            if stage is None:
                raise WorkspaceTaskOverlayStageNotFound()
            if operation is None:
                raise WorkspaceChangeOperationNotFound()
            if (
                stage.state != WorkspaceTaskOverlayStageState.STAGING
                or operation.kind == WorkspaceChangeKind.DELETE
                or operation.result_sha256 is None
                or operation.result_size_bytes is None
            ):
                raise WorkspaceChangeContentInvalid()
            expected_sha256 = operation.result_sha256
            expected_size = operation.result_size_bytes
        if content_length != expected_size:
            raise WorkspaceChangeContentInvalid()
        key = BlobStore.task_overlay_entry_key(task_id, operation_id)
        try:
            staged = await self._snapshot_capturer.blob_store.stage_async_stream(
                key,
                chunks,
                max_bytes=WorkspaceLimits().max_file_bytes,
            )
        except BlobStoreError as error:
            raise WorkspaceChangeContentInvalid() from error
        if staged.size_bytes != expected_size or staged.sha256 != expected_sha256:
            self._snapshot_capturer.blob_store.discard(staged)
            raise WorkspaceChangeContentInvalid()

        promoted = False
        try:
            async with self._session_factory() as session, session.begin():
                task, workspace, binding = await self._lock_workspace_task(session, task_id)
                await self._validate_workspace_task(session, task, workspace, binding, self._now())
                stage = await session.scalar(
                    select(WorkspaceTaskOverlayStage)
                    .where(
                        WorkspaceTaskOverlayStage.id == stage_id,
                        WorkspaceTaskOverlayStage.task_id == task.id,
                    )
                    .with_for_update()
                )
                operation = await session.scalar(
                    select(WorkspaceTaskOverlayStageOperation)
                    .where(
                        WorkspaceTaskOverlayStageOperation.id == operation_id,
                        WorkspaceTaskOverlayStageOperation.stage_id == stage_id,
                    )
                    .with_for_update()
                )
                if stage is None:
                    raise WorkspaceTaskOverlayStageNotFound()
                if operation is None:
                    raise WorkspaceChangeOperationNotFound()
                if (
                    stage.state != WorkspaceTaskOverlayStageState.STAGING
                    or operation.result_sha256 != expected_sha256
                    or operation.result_size_bytes != expected_size
                ):
                    raise WorkspaceChangeContentInvalid()
                if operation.blob_key is not None:
                    self._snapshot_capturer.blob_store.discard(staged)
                    prior = self._snapshot_capturer.blob_store.read_exact(
                        operation.blob_key, expected_size=expected_size
                    )
                    if sha256(prior).hexdigest() != expected_sha256:
                        raise WorkspaceChangeContentInvalid()
                else:
                    self._snapshot_capturer.blob_store.promote(staged)
                    promoted = True
                    operation.blob_key = key
                task.last_activity_at = self._now()
                task.expires_at = task.last_activity_at + _WORKSPACE_TASK_RETENTION
                await session.flush()
                operations = await self._task_overlay_stage_operations(session, stage.id)
                result = self._to_task_overlay_stage_view(stage, operations)
        except Exception:
            if not promoted:
                self._snapshot_capturer.blob_store.discard(staged)
            else:
                self._snapshot_capturer.blob_store.delete(key)
            raise
        return result

    async def seal_task_overlay(self, task_id: UUID, stage_id: UUID) -> WorkspaceTaskView:
        obsolete_blob_keys: set[str] = set()
        async with self._session_factory() as session, session.begin():
            task, workspace, binding = await self._lock_workspace_task(session, task_id)
            now = self._now()
            await self._validate_workspace_task(session, task, workspace, binding, now)
            stage = await session.scalar(
                select(WorkspaceTaskOverlayStage)
                .where(
                    WorkspaceTaskOverlayStage.id == stage_id,
                    WorkspaceTaskOverlayStage.task_id == task.id,
                )
                .with_for_update()
            )
            if stage is None:
                raise WorkspaceTaskOverlayStageNotFound()
            snapshot = await self._task_base_snapshot(session, task)
            if stage.state == WorkspaceTaskOverlayStageState.ABANDONED:
                raise WorkspaceTaskStageConflict()
            if stage.state == WorkspaceTaskOverlayStageState.SEALED:
                return self._to_workspace_task_view(task, snapshot)
            if stage.expected_overlay_version != task.overlay_version:
                raise WorkspaceTaskVersionMismatch()
            operations = await self._task_overlay_stage_operations(
                session, stage.id, for_update=True
            )
            if any(
                operation.kind != WorkspaceChangeKind.DELETE and operation.blob_key is None
                for operation in operations
            ):
                raise WorkspaceChangeContentInvalid()
            base_entries = tuple(
                (
                    await session.scalars(
                        select(WorkspaceSnapshotEntry)
                        .where(WorkspaceSnapshotEntry.snapshot_id == snapshot.id)
                        .order_by(WorkspaceSnapshotEntry.ordinal)
                    )
                ).all()
            )
            base_files = tuple(
                SnapshotFile(entry.relative_path, entry.casefolded_path_key, entry.sha256)
                for entry in base_entries
            )
            previous_rows = await self._task_overlay_entries(session, task.id, for_update=True)
            previous_specs = tuple(self._task_overlay_entry_spec(row) for row in previous_rows)
            operation_specs = tuple(
                self._task_stage_operation_spec(operation) for operation in operations
            )
            staged_blob_keys = {
                operation.relative_path: operation.blob_key
                for operation in operations
                if operation.kind != WorkspaceChangeKind.DELETE and operation.blob_key is not None
            }
            try:
                composed = compose_task_overlay(
                    base_files,
                    previous_specs,
                    operation_specs,
                    staged_blob_keys=staged_blob_keys,
                )
            except TaskOverlayError as error:
                raise WorkspaceChangeSetInvalid() from error
            effective_sizes = {entry.relative_path: entry.size_bytes for entry in base_entries}
            for entry in composed:
                if entry.kind == WorkspaceChangeKind.DELETE:
                    effective_sizes.pop(entry.relative_path, None)
                elif entry.size_bytes is not None:
                    effective_sizes[entry.relative_path] = entry.size_bytes
            limits = WorkspaceLimits()
            try:
                limits.validate_file_count(len(effective_sizes))
                limits.validate_snapshot_size(sum(effective_sizes.values()))
            except ValueError as error:
                raise WorkspaceChangeSetInvalid() from error

            retained_keys = {entry.blob_key for entry in composed if entry.blob_key is not None}
            obsolete_blob_keys = {
                entry.blob_key for entry in previous_rows if entry.blob_key is not None
            } | {operation.blob_key for operation in operations if operation.blob_key is not None}
            obsolete_blob_keys.difference_update(retained_keys)
            await session.execute(
                delete(WorkspaceTaskOverlayEntry).where(
                    WorkspaceTaskOverlayEntry.task_id == task.id
                )
            )
            await session.flush()
            session.add_all(
                WorkspaceTaskOverlayEntry(
                    id=uuid4(),
                    task_id=task.id,
                    relative_path=entry.relative_path,
                    casefolded_path_key=entry.relative_path.casefold(),
                    change_kind=entry.kind,
                    baseline_sha256=entry.baseline_sha256,
                    result_sha256=entry.result_sha256,
                    result_size_bytes=entry.size_bytes,
                    blob_key=entry.blob_key,
                )
                for entry in composed
            )
            stage.state = WorkspaceTaskOverlayStageState.SEALED
            stage.sealed_at = now
            task.overlay_version += 1
            task.last_activity_at = now
            task.expires_at = now + _WORKSPACE_TASK_RETENTION
            await session.flush()
            result = self._to_workspace_task_view(task, snapshot)
        for key in obsolete_blob_keys:
            try:
                self._snapshot_capturer.blob_store.delete(key)
            except BlobStoreError:
                continue
        return result

    async def list_workspace_task_files(
        self,
        task_id: UUID,
        cursor: int | None,
    ) -> WorkspaceTaskFileCollection:
        now = self._now()
        async with self._session_factory() as session, session.begin():
            task, workspace, binding = await self._lock_workspace_task(session, task_id)
            await self._validate_workspace_task(session, task, workspace, binding, now)
            snapshot = await self._task_base_snapshot(session, task)
            entries = await self._task_file_refs(session, task, snapshot)
            start = cursor or 0
            limit = _UNRESOLVED_LEASE_PAGE_SIZE
            items = [entry for entry, _ in entries[start : start + limit]]
            next_cursor = start + len(items) if start + len(items) < len(entries) else None
            task.last_activity_at = now
            task.expires_at = now + _WORKSPACE_TASK_RETENTION
            await session.flush()
            return WorkspaceTaskFileCollection(
                task_id=task.id,
                overlay_version=task.overlay_version,
                items=items,
                next_cursor=next_cursor,
            )

    async def read_workspace_task_file(
        self,
        task_id: UUID,
        entry_id: UUID,
    ) -> tuple[bytes, int, str]:
        now = self._now()
        async with self._session_factory() as session, session.begin():
            task, workspace, binding = await self._lock_workspace_task(session, task_id)
            await self._validate_workspace_task(session, task, workspace, binding, now)
            snapshot = await self._task_base_snapshot(session, task)
            refs = await self._task_file_refs(session, task, snapshot)
            selected = next((ref for ref in refs if ref[0].entry_id == entry_id), None)
            if selected is None:
                raise WorkspaceSnapshotEntryNotFound()
            entry, blob_key = selected
            task.last_activity_at = now
            task.expires_at = now + _WORKSPACE_TASK_RETENTION
            await session.flush()
        content = await asyncio.to_thread(
            self._snapshot_capturer.blob_store.read_exact,
            blob_key,
            expected_size=entry.size_bytes,
        )
        return content, entry.size_bytes, entry.sha256

    async def commit_workspace_task(
        self,
        task_id: UUID,
        request: WorkspaceTaskCommit,
    ) -> WorkspaceChangeSetView | None:
        immediate_result: WorkspaceChangeSetView | None = None
        task_blobs_to_clear = False
        copied_change_blobs: set[str] = set()
        change_request: WorkspaceChangeSetCreate | None = None
        sealed_draft: WorkspaceTaskDraftReference | None = None
        overlay_entries: tuple[WorkspaceTaskOverlayEntry, ...] = ()
        lease_id = request.lease_id
        try:
            async with self._session_factory() as session, session.begin():
                task, workspace, binding = await self._lock_workspace_task(session, task_id)
                now = self._now()
                await self._validate_workspace_task(session, task, workspace, binding, now)
                lease = await session.scalar(
                    select(WorkspaceRunLease)
                    .where(WorkspaceRunLease.id == lease_id)
                    .with_for_update()
                )
                if (
                    lease is None
                    or lease.workspace_id != task.workspace_id
                    or lease.thread_id != task.thread_id
                    or lease.workspace_binding_id != task.workspace_binding_id
                    or lease.workspace_binding_version != task.workspace_binding_version
                ):
                    raise WorkspaceRunLeaseStateMismatch()

                existing = await session.scalar(
                    select(WorkspaceChangeSet)
                    .where(WorkspaceChangeSet.lease_id == lease.id)
                    .with_for_update()
                )
                generation = lease.sandbox_generation
                if generation is None and request.draft_reference is not None:
                    sealed_draft = request.draft_reference
                    if sealed_draft.overlay_version != request.expected_overlay_version:
                        raise WorkspaceTaskVersionMismatch()
                    generation = await self._validate_sealed_draft_commit(
                        session, task, lease, sealed_draft, existing=existing
                    )
                elif generation is None and existing is not None:
                    raise WorkspaceRunLeaseStateMismatch()
                if existing is not None:
                    changes = await self._changes_for_set(session, existing.id)
                    overlay_entries = await self._task_overlay_entries(session, task.id)
                    if existing.state == WorkspaceChangeSetState.APPLIED and overlay_entries:
                        if task.overlay_version != request.expected_overlay_version:
                            raise WorkspaceTaskVersionMismatch()
                        await session.execute(
                            delete(WorkspaceTaskOverlayEntry).where(
                                WorkspaceTaskOverlayEntry.task_id == task.id
                            )
                        )
                        task.base_snapshot_id = None
                        task.overlay_version += 1
                        task.last_activity_at = now
                        task.expires_at = now + _WORKSPACE_TASK_RETENTION
                        task_blobs_to_clear = True
                        await session.flush()
                    elif (
                        overlay_entries and task.overlay_version != request.expected_overlay_version
                    ):
                        raise WorkspaceTaskVersionMismatch()
                    immediate_result = self._to_changeset_view(existing, changes)
                else:
                    if task.overlay_version != request.expected_overlay_version:
                        raise WorkspaceTaskVersionMismatch()
                    overlay_entries = await self._task_overlay_entries(session, task.id)
                    if not overlay_entries:
                        return None
                    if request.draft_reference is not None:
                        await self._validate_task_draft(session, task, request.draft_reference)
                    if (
                        lease.state != WorkspaceRunLeaseState.ACTIVE
                        or lease.snapshot_id is None
                        or generation is None
                    ):
                        raise WorkspaceRunLeaseStateMismatch()
                    snapshot = await session.scalar(
                        select(WorkspaceSnapshot).where(
                            WorkspaceSnapshot.id == lease.snapshot_id,
                            WorkspaceSnapshot.workspace_id == task.workspace_id,
                            WorkspaceSnapshot.workspace_binding_id == binding.id,
                            WorkspaceSnapshot.workspace_binding_version == binding.binding_version,
                            WorkspaceSnapshot.state == WorkspaceSnapshotState.COMMITTED,
                        )
                    )
                    if snapshot is None:
                        raise WorkspaceSnapshotNotFound()
                    snapshot_files = await self._snapshot_files(session, snapshot.id)
                    snapshot_by_path = {entry.relative_path: entry for entry in snapshot_files}
                    snapshot_by_casefold = {
                        entry.casefolded_path_key: entry for entry in snapshot_files
                    }
                    change_specs = tuple(
                        WorkspaceChangeSpec(
                            kind=WorkspaceChangeKind(entry.change_kind),
                            relative_path=entry.relative_path,
                            baseline_sha256=entry.baseline_sha256,
                            result_sha256=entry.result_sha256,
                            size_bytes=entry.result_size_bytes,
                        )
                        for entry in overlay_entries
                    )
                    baseline_conflict = False
                    for entry in overlay_entries:
                        current = snapshot_by_path.get(entry.relative_path)
                        folded = snapshot_by_casefold.get(entry.casefolded_path_key)
                        if entry.change_kind == WorkspaceChangeKind.ADD:
                            baseline_conflict |= current is not None or folded is not None
                        else:
                            baseline_conflict |= (
                                current is None or current.sha256 != entry.baseline_sha256
                            )
                    async with workspace_file_operation_lock(session, task.workspace_id):
                        filesystem_conflict = bool(
                            await asyncio.to_thread(
                                revalidate_workspace_changes,
                                Path(binding.canonical_root_private),
                                change_specs,
                                snapshot_files,
                            )
                        )
                    if baseline_conflict or filesystem_conflict:
                        changeset = WorkspaceChangeSet(
                            id=uuid4(),
                            workspace_id=task.workspace_id,
                            workspace_binding_id=binding.id,
                            workspace_binding_version=binding.binding_version,
                            lease_id=lease.id,
                            snapshot_id=snapshot.id,
                            sandbox_generation=generation,
                            state=WorkspaceChangeSetState.CONFLICTED,
                            expires_at=now + _CHANGESET_RETENTION,
                        )
                        session.add(changeset)
                        await session.flush()
                        conflicted_changes: list[WorkspaceChange] = []
                        for ordinal, entry in enumerate(overlay_entries):
                            operation_id = uuid4()
                            result_blob_key = None
                            if entry.change_kind != WorkspaceChangeKind.DELETE:
                                if (
                                    entry.blob_key is None
                                    or entry.result_sha256 is None
                                    or entry.result_size_bytes is None
                                ):
                                    raise WorkspaceChangeContentInvalid()
                                content = await _run_blocking_file_operation(
                                    self._snapshot_capturer.blob_store.read_exact,
                                    entry.blob_key,
                                    expected_size=entry.result_size_bytes,
                                )
                                result_blob_key = BlobStore.changeset_operation_key(
                                    changeset.id,
                                    operation_id,
                                )
                                staged = await _run_blocking_file_operation(
                                    self._snapshot_capturer.blob_store.stage_stream,
                                    result_blob_key,
                                    (content,),
                                    max_bytes=WorkspaceLimits().max_file_bytes,
                                )
                                if staged.sha256 != entry.result_sha256:
                                    self._snapshot_capturer.blob_store.discard(staged)
                                    raise WorkspaceChangeContentInvalid()
                                await _run_blocking_file_operation(
                                    self._snapshot_capturer.blob_store.promote,
                                    staged,
                                )
                                copied_change_blobs.add(result_blob_key)
                            conflicted_changes.append(
                                WorkspaceChange(
                                    id=operation_id,
                                    changeset_id=changeset.id,
                                    ordinal=ordinal,
                                    client_operation_id=uuid4(),
                                    kind=WorkspaceChangeKind(entry.change_kind),
                                    relative_path=entry.relative_path,
                                    casefolded_path_key=entry.casefolded_path_key,
                                    baseline_sha256=entry.baseline_sha256,
                                    result_sha256=entry.result_sha256,
                                    result_size_bytes=entry.result_size_bytes,
                                    result_blob_key=result_blob_key,
                                )
                            )
                        session.add_all(conflicted_changes)
                        lease.state = WorkspaceRunLeaseState.STAGING
                        await session.flush()
                        immediate_result = self._to_changeset_view(
                            changeset, tuple(conflicted_changes)
                        )
                    else:
                        request_operations: list[WorkspaceChangeOperation] = []
                        for entry in overlay_entries:
                            kind = WorkspaceChangeKind(entry.change_kind)
                            if kind == WorkspaceChangeKind.ADD:
                                if entry.result_sha256 is None or entry.result_size_bytes is None:
                                    raise WorkspaceChangeContentInvalid()
                                request_operations.append(
                                    WorkspaceChangeAdd(
                                        kind=kind,
                                        result_sha256=entry.result_sha256,
                                        size_bytes=entry.result_size_bytes,
                                        client_operation_id=uuid4(),
                                        relative_path=entry.relative_path,
                                    )
                                )
                            elif kind == WorkspaceChangeKind.MODIFY:
                                if (
                                    entry.baseline_sha256 is None
                                    or entry.result_sha256 is None
                                    or entry.result_size_bytes is None
                                ):
                                    raise WorkspaceChangeContentInvalid()
                                request_operations.append(
                                    WorkspaceChangeModify(
                                        kind=kind,
                                        baseline_sha256=entry.baseline_sha256,
                                        result_sha256=entry.result_sha256,
                                        size_bytes=entry.result_size_bytes,
                                        client_operation_id=uuid4(),
                                        relative_path=entry.relative_path,
                                    )
                                )
                            else:
                                if entry.baseline_sha256 is None:
                                    raise WorkspaceChangeContentInvalid()
                                request_operations.append(
                                    WorkspaceChangeDelete(
                                        kind=kind,
                                        baseline_sha256=entry.baseline_sha256,
                                        client_operation_id=uuid4(),
                                        relative_path=entry.relative_path,
                                    )
                                )
                        change_request = WorkspaceChangeSetCreate(
                            snapshot_id=snapshot.id,
                            sandbox_generation=generation,
                            operations=request_operations,
                        )
        except Exception:
            for key in copied_change_blobs:
                self._snapshot_capturer.blob_store.delete(key)
            raise

        if immediate_result is not None:
            if task_blobs_to_clear:
                self._cleanup_task_overlay_blobs(task_id)
            return await self._continue_task_commit(
                task_id,
                lease_id,
                request.expected_overlay_version,
                immediate_result,
                overlay_entries,
            )
        if change_request is None:
            raise WorkspaceApplyRecoveryRequired()

        changeset_view = await self._stage_workspace_changeset(
            lease_id,
            change_request,
            sealed_draft=(task_id, sealed_draft) if sealed_draft is not None else None,
        )
        return await self._continue_task_commit(
            task_id,
            lease_id,
            request.expected_overlay_version,
            changeset_view,
            overlay_entries,
        )

    async def _continue_task_commit(
        self,
        task_id: UUID,
        lease_id: UUID,
        expected_overlay_version: int,
        changeset_view: WorkspaceChangeSetView,
        overlay_entries: tuple[WorkspaceTaskOverlayEntry, ...],
    ) -> WorkspaceChangeSetView:
        if changeset_view.state == WorkspaceChangeSetState.CONFLICTED:
            return changeset_view
        if changeset_view.state == WorkspaceChangeSetState.STAGING:
            changeset, changes = await self._workspace_changeset_rows_for_lease(lease_id)
            if changeset.id != changeset_view.changeset_id:
                raise WorkspaceChangeSetNotFound()
            overlay_by_path = {entry.relative_path: entry for entry in overlay_entries}
            operation_ids = {
                operation.client_operation_id: operation.operation_id
                for operation in changeset_view.operations
            }
            for change in changes:
                if change.kind == WorkspaceChangeKind.DELETE or change.result_blob_key is not None:
                    continue
                overlay_entry = overlay_by_path.get(change.relative_path)
                operation_id = operation_ids.get(change.client_operation_id)
                if (
                    overlay_entry is None
                    or overlay_entry.blob_key is None
                    or overlay_entry.result_size_bytes is None
                    or operation_id is None
                ):
                    raise WorkspaceChangeContentInvalid()
                content = await _run_blocking_file_operation(
                    self._snapshot_capturer.blob_store.read_exact,
                    overlay_entry.blob_key,
                    expected_size=overlay_entry.result_size_bytes,
                )

                async def content_chunks(chunk: bytes = content) -> AsyncIterable[bytes]:
                    yield chunk

                try:
                    changeset_view = await self.upload_workspace_changeset_content(
                        changeset.id,
                        operation_id,
                        content_chunks(),
                        overlay_entry.result_size_bytes,
                    )
                except WorkspaceSyncConflict:
                    return await self._workspace_changeset_for_lease(lease_id)
                if changeset_view.state == WorkspaceChangeSetState.CONFLICTED:
                    return changeset_view
        if changeset_view.state != WorkspaceChangeSetState.READY:
            return changeset_view
        try:
            changeset_view = await self.apply_workspace_changeset(changeset_view.changeset_id)
        except WorkspaceSyncConflict:
            return await self._workspace_changeset_for_lease(lease_id)
        if changeset_view.state == WorkspaceChangeSetState.APPLIED:
            await self._clear_applied_task_overlay(
                task_id,
                lease_id,
                expected_overlay_version,
            )
            self._cleanup_task_overlay_blobs(task_id)
        return changeset_view

    async def _workspace_changeset_rows_for_lease(
        self,
        lease_id: UUID,
    ) -> tuple[WorkspaceChangeSet, tuple[WorkspaceChange, ...]]:
        async with self._session_factory() as session:
            changeset = await session.scalar(
                select(WorkspaceChangeSet).where(WorkspaceChangeSet.lease_id == lease_id)
            )
            if changeset is None:
                raise WorkspaceChangeSetNotFound()
            return changeset, await self._changes_for_set(session, changeset.id)

    async def _workspace_changeset_for_lease(self, lease_id: UUID) -> WorkspaceChangeSetView:
        changeset, changes = await self._workspace_changeset_rows_for_lease(lease_id)
        return self._to_changeset_view(changeset, changes)

    async def _clear_applied_task_overlay(
        self,
        task_id: UUID,
        lease_id: UUID,
        expected_overlay_version: int,
    ) -> None:
        async with self._session_factory() as session, session.begin():
            task, workspace, binding = await self._lock_workspace_task(session, task_id)
            await self._validate_workspace_task(session, task, workspace, binding, self._now())
            changeset = await session.scalar(
                select(WorkspaceChangeSet)
                .where(WorkspaceChangeSet.lease_id == lease_id)
                .with_for_update()
            )
            if changeset is None or changeset.state != WorkspaceChangeSetState.APPLIED:
                raise WorkspaceApplyRecoveryRequired()
            entries = await self._task_overlay_entries(session, task.id, for_update=True)
            if not entries:
                return
            if task.overlay_version != expected_overlay_version:
                raise WorkspaceTaskVersionMismatch()
            await session.execute(
                delete(WorkspaceTaskOverlayEntry).where(
                    WorkspaceTaskOverlayEntry.task_id == task.id
                )
            )
            task.base_snapshot_id = None
            task.overlay_version += 1
            task.last_activity_at = self._now()
            task.expires_at = task.last_activity_at + _WORKSPACE_TASK_RETENTION
            await session.flush()

    def _cleanup_task_overlay_blobs(self, task_id: UUID) -> None:
        try:
            self._snapshot_capturer.blob_store.cleanup_prefix(
                f"workspace-sync/task-overlays/{task_id}"
            )
        except BlobStoreError:
            return

    async def capture_workspace_snapshot(
        self,
        workspace_id: UUID,
        lease_id: UUID,
    ) -> WorkspaceSnapshot:
        snapshot_id: UUID | None = None
        captured: WorkspaceSnapshotCapture | None = None
        try:
            async with self._session_factory() as session, session.begin():
                workspace, binding = await self._get_workspace_and_binding(
                    session, workspace_id, for_update=True
                )
                lease = await session.scalar(
                    select(WorkspaceRunLease)
                    .where(WorkspaceRunLease.id == lease_id)
                    .with_for_update()
                )
                if lease is None or lease.workspace_id != workspace.id:
                    raise WorkspaceRunLeaseNotFound()
                if lease.snapshot_id is not None:
                    snapshot = await session.scalar(
                        select(WorkspaceSnapshot).where(WorkspaceSnapshot.id == lease.snapshot_id)
                    )
                    if snapshot is None or snapshot.state != WorkspaceSnapshotState.COMMITTED:
                        raise WorkspaceSnapshotNotFound()
                    return snapshot
                if not self._is_preparing_lease_for_binding(lease, workspace, binding):
                    raise WorkspaceSnapshotChanged()
                assert lease is not None
                snapshot_id = uuid4()
                async with workspace_file_operation_lock(session, workspace.id):
                    captured = await _run_blocking_file_operation(
                        self._snapshot_capturer.capture,
                        Path(binding.canonical_root_private),
                        snapshot_id=snapshot_id,
                    )
                snapshot = WorkspaceSnapshot(
                    id=snapshot_id,
                    workspace_id=workspace.id,
                    workspace_binding_id=binding.id,
                    workspace_binding_version=binding.binding_version,
                    workspace_revision=binding.workspace_revision,
                    sync_policy_version=binding.sync_policy_version,
                    state=WorkspaceSnapshotState.COMMITTED,
                    manifest_digest=captured.manifest_digest,
                    committed_at=self._now(),
                )
                entries = tuple(
                    WorkspaceSnapshotEntry(
                        id=entry.id,
                        snapshot_id=snapshot.id,
                        ordinal=entry.ordinal,
                        relative_path=entry.relative_path,
                        casefolded_path_key=entry.casefolded_path_key,
                        sha256=entry.sha256,
                        size_bytes=entry.size_bytes,
                        blob_key=entry.blob_key,
                    )
                    for entry in captured.entries
                )
                session.add(snapshot)
                session.add_all(entries)
                await session.flush()
                lease.snapshot_id = snapshot.id
                lease.state = WorkspaceRunLeaseState.ACTIVE
                lease.heartbeat_deadline = self._now() + _LEASE_HEARTBEAT_DEADLINE
                await session.flush()
                return snapshot
        except BaseException:
            if captured is not None and snapshot_id is not None:
                self._snapshot_capturer.cleanup(snapshot_id)
            raise

    async def acquire_workspace_run_lease(
        self,
        workspace_id: UUID,
        request: WorkspaceRunLeaseAcquire,
    ) -> WorkspaceRunLeaseView:
        try:
            async with self._session_factory() as session, session.begin():
                workspace, binding = await self._get_workspace_and_binding(
                    session, workspace_id, for_update=True
                )
                await self._require_current_active_binding(
                    session, workspace, binding, request.workspace_binding_version
                )
                existing = await session.scalar(
                    select(WorkspaceRunLease).where(
                        WorkspaceRunLease.workspace_id == workspace.id,
                        WorkspaceRunLease.thread_id == request.thread_id,
                        WorkspaceRunLease.run_id == request.run_id,
                        WorkspaceRunLease.workspace_binding_version
                        == request.workspace_binding_version,
                    )
                )
                if existing is not None:
                    return self._to_run_lease_view(existing, binding)

                lease = WorkspaceRunLease(
                    id=uuid4(),
                    workspace_id=workspace.id,
                    workspace_binding_id=binding.id,
                    workspace_binding_version=binding.binding_version,
                    thread_id=request.thread_id,
                    run_id=request.run_id,
                    state=WorkspaceRunLeaseState.PREPARING,
                    heartbeat_deadline=self._now() + _LEASE_HEARTBEAT_DEADLINE,
                )
                session.add(lease)
                await session.flush()
                return self._to_run_lease_view(lease, binding)
        except IntegrityError as error:
            winner = await self._get_idempotent_lease(workspace_id, request)
            if winner is None:
                raise WorkspaceBusy() from error
            lease, binding = winner
            return self._to_run_lease_view(lease, binding)

    async def heartbeat_workspace_run_lease(
        self,
        lease_id: UUID,
        request: WorkspaceRunLeaseHeartbeat,
    ) -> WorkspaceRunLeaseView:
        stale = False
        response: WorkspaceRunLeaseView | None = None
        async with self._session_factory() as session, session.begin():
            lease = await session.scalar(
                select(WorkspaceRunLease).where(WorkspaceRunLease.id == lease_id).with_for_update()
            )
            if lease is None:
                raise WorkspaceRunLeaseNotFound()
            if lease.state in _TERMINAL_LEASE_STATES:
                raise WorkspaceRunLeaseTerminal()
            binding = await self._lease_binding(session, lease)
            workspace = await session.scalar(
                select(Workspace).where(Workspace.id == lease.workspace_id)
            )
            if (
                workspace is None
                or workspace.status == WorkspaceStatus.ARCHIVED
                or binding.status == WorkspaceBindingStatus.REVOKED
                or binding.binding_version != lease.workspace_binding_version
            ):
                raise WorkspaceBindingChanged()
            if lease.heartbeat_deadline is not None and lease.heartbeat_deadline <= self._now():
                if lease.snapshot_id is not None:
                    lease.state = WorkspaceRunLeaseState.INTERRUPTED
                stale = True
            elif (
                lease.state == WorkspaceRunLeaseState.ACTIVE
                and request.state == WorkspaceRunLeaseState.ACTIVE
                and lease.sandbox_generation is None
                and request.sandbox_generation is not None
            ):
                lease.sandbox_generation = request.sandbox_generation
                lease.heartbeat_deadline = self._now() + _LEASE_HEARTBEAT_DEADLINE
                response = self._to_run_lease_view(lease, binding)
                await session.flush()
            elif (
                lease.state == WorkspaceRunLeaseState.INTERRUPTED
                and request.state == WorkspaceRunLeaseState.ACTIVE
                and lease.sandbox_generation == request.sandbox_generation
            ):
                lease.state = WorkspaceRunLeaseState.ACTIVE
                lease.heartbeat_deadline = self._now() + _LEASE_HEARTBEAT_DEADLINE
                response = self._to_run_lease_view(lease, binding)
                await session.flush()
            elif (
                lease.state != request.state
                or lease.sandbox_generation != request.sandbox_generation
            ):
                raise WorkspaceRunLeaseStateMismatch()
            else:
                lease.heartbeat_deadline = self._now() + _LEASE_HEARTBEAT_DEADLINE
                response = self._to_run_lease_view(lease, binding)
                await session.flush()
        if stale:
            raise WorkspaceRunLeaseStale()
        assert response is not None
        return response

    async def complete_workspace_run_lease(self, lease_id: UUID) -> WorkspaceRunLeaseView:
        async with self._session_factory() as session, session.begin():
            lease = await session.scalar(
                select(WorkspaceRunLease).where(WorkspaceRunLease.id == lease_id).with_for_update()
            )
            if lease is None:
                raise WorkspaceRunLeaseNotFound()
            binding = await self._lease_binding(session, lease)
            if lease.state == WorkspaceRunLeaseState.COMPLETED:
                return self._to_run_lease_view(lease, binding)
            if (
                lease.state != WorkspaceRunLeaseState.ACTIVE
                or lease.snapshot_id is None
                or lease.sandbox_generation is None
            ):
                raise WorkspaceRunLeaseStateMismatch()
            lease.state = WorkspaceRunLeaseState.COMPLETED
            lease.heartbeat_deadline = None
            await session.flush()
            return self._to_run_lease_view(lease, binding)

    async def get_workspace_run_lease(self, lease_id: UUID) -> WorkspaceRunLeaseView:
        """Read one exact lease, including terminal state, for runtime reconciliation."""
        async with self._session_factory() as session:
            lease = await session.scalar(
                select(WorkspaceRunLease).where(WorkspaceRunLease.id == lease_id)
            )
            if lease is None:
                raise WorkspaceRunLeaseNotFound()
            binding = await self._lease_binding(session, lease)
            return self._to_run_lease_view(lease, binding)

    async def interrupt_workspace_run_lease(self, lease_id: UUID) -> WorkspaceRunLeaseView:
        return await self._terminate_workspace_run_lease(
            lease_id, WorkspaceRunLeaseState.INTERRUPTED
        )

    async def abort_workspace_run_lease(self, lease_id: UUID) -> WorkspaceRunLeaseView:
        return await self._terminate_workspace_run_lease(lease_id, WorkspaceRunLeaseState.ABORTED)

    async def capture_snapshot_for_lease(self, lease_id: UUID) -> WorkspaceSnapshotView:
        async with self._session_factory() as session:
            lease = await session.scalar(
                select(WorkspaceRunLease).where(WorkspaceRunLease.id == lease_id)
            )
            if lease is None:
                raise WorkspaceRunLeaseNotFound()
            workspace_id = lease.workspace_id
        snapshot = await self.capture_workspace_snapshot(workspace_id, lease_id)
        return self._to_snapshot_view(snapshot)

    async def list_workspace_snapshot_entries(
        self,
        snapshot_id: UUID,
        cursor: int | None,
    ) -> WorkspaceSnapshotEntryCollection:
        async with self._session_factory() as session:
            snapshot = await session.scalar(
                select(WorkspaceSnapshot).where(WorkspaceSnapshot.id == snapshot_id)
            )
            if snapshot is None:
                raise WorkspaceSnapshotNotFound()
            statement = (
                select(WorkspaceSnapshotEntry)
                .where(WorkspaceSnapshotEntry.snapshot_id == snapshot.id)
                .order_by(WorkspaceSnapshotEntry.ordinal)
                .limit(_UNRESOLVED_LEASE_PAGE_SIZE + 1)
            )
            if cursor is not None:
                statement = statement.where(WorkspaceSnapshotEntry.ordinal > cursor)
            entries = list((await session.scalars(statement)).all())
        items = entries[:_UNRESOLVED_LEASE_PAGE_SIZE]
        next_cursor = items[-1].ordinal if len(entries) > len(items) and items else None
        return WorkspaceSnapshotEntryCollection(
            snapshot_id=snapshot.id,
            manifest_digest=snapshot.manifest_digest,
            items=[self._to_snapshot_entry_view(entry) for entry in items],
            next_cursor=next_cursor,
        )

    async def read_workspace_snapshot_entry(
        self,
        snapshot_id: UUID,
        entry_id: UUID,
    ) -> tuple[bytes, int, str]:
        async with self._session_factory() as session:
            snapshot = await session.scalar(
                select(WorkspaceSnapshot).where(WorkspaceSnapshot.id == snapshot_id)
            )
            if snapshot is None:
                raise WorkspaceSnapshotNotFound()
            entry = await session.scalar(
                select(WorkspaceSnapshotEntry).where(
                    WorkspaceSnapshotEntry.id == entry_id,
                    WorkspaceSnapshotEntry.snapshot_id == snapshot.id,
                )
            )
            if entry is None or entry.blob_key is None:
                raise WorkspaceSnapshotEntryNotFound()
            blob_key = entry.blob_key
            size_bytes = entry.size_bytes
            sha256 = entry.sha256
        content = await asyncio.to_thread(
            self._snapshot_capturer.blob_store.read_exact,
            blob_key,
            expected_size=size_bytes,
        )
        return content, size_bytes, sha256

    async def list_unresolved_workspace_run_leases(
        self,
        *,
        workspace_id: UUID | None,
        thread_id: UUID | None,
    ) -> list[WorkspaceUnresolvedLeaseView]:
        async with self._session_factory() as session:
            statement = (
                select(WorkspaceRunLease)
                .where(WorkspaceRunLease.state.not_in(_TERMINAL_LEASE_STATES))
                .order_by(WorkspaceRunLease.created_at, WorkspaceRunLease.id)
                .limit(_UNRESOLVED_LEASE_PAGE_SIZE)
            )
            if workspace_id is not None:
                statement = statement.where(WorkspaceRunLease.workspace_id == workspace_id)
            if thread_id is not None:
                statement = statement.where(WorkspaceRunLease.thread_id == thread_id)
            leases = list((await session.scalars(statement)).all())
            change_sets_by_lease: dict[UUID, WorkspaceChangeSet] = {}
            if leases:
                change_sets = await session.scalars(
                    select(WorkspaceChangeSet).where(
                        WorkspaceChangeSet.lease_id.in_([lease.id for lease in leases])
                    )
                )
                change_sets_by_lease = {changeset.lease_id: changeset for changeset in change_sets}
        return [
            WorkspaceUnresolvedLeaseView(
                lease_id=lease.id,
                workspace_id=lease.workspace_id,
                thread_id=lease.thread_id,
                workspace_binding_version=lease.workspace_binding_version,
                state=lease.state,
                heartbeat_deadline=lease.heartbeat_deadline,
                snapshot_id=lease.snapshot_id,
                sandbox_generation=lease.sandbox_generation,
                change_set_id=(
                    change_sets_by_lease[lease.id].id if lease.id in change_sets_by_lease else None
                ),
                change_set_state=(
                    change_sets_by_lease[lease.id].state
                    if lease.id in change_sets_by_lease
                    else None
                ),
            )
            for lease in leases
        ]

    async def stage_workspace_changeset(
        self,
        lease_id: UUID,
        request: WorkspaceChangeSetCreate,
    ) -> WorkspaceChangeSetView:
        return await self._stage_workspace_changeset(lease_id, request)

    async def _stage_workspace_changeset(
        self,
        lease_id: UUID,
        request: WorkspaceChangeSetCreate,
        *,
        sealed_draft: tuple[UUID, WorkspaceTaskDraftReference] | None = None,
    ) -> WorkspaceChangeSetView:
        request_specs = tuple(
            self._request_change_spec(operation) for operation in request.operations
        )
        async with self._session_factory() as session, session.begin():
            task = None
            if sealed_draft is not None:
                task, workspace, binding = await self._lock_workspace_task(session, sealed_draft[0])
                await self._validate_workspace_task(session, task, workspace, binding, self._now())
            else:
                workspace_id = await session.scalar(
                    select(WorkspaceRunLease.workspace_id).where(WorkspaceRunLease.id == lease_id)
                )
                if workspace_id is None:
                    raise WorkspaceRunLeaseNotFound()
                # The ChangeSet insert needs binding foreign-key locks. Take the
                # same owner locks as draft abandonment before locking the lease.
                await self._get_workspace_and_binding(session, workspace_id, for_update=True)
            lease = await session.scalar(
                select(WorkspaceRunLease).where(WorkspaceRunLease.id == lease_id).with_for_update()
            )
            if lease is None:
                raise WorkspaceRunLeaseNotFound()
            existing = await session.scalar(
                select(WorkspaceChangeSet)
                .where(WorkspaceChangeSet.lease_id == lease.id)
                .with_for_update()
            )
            if sealed_draft is not None and task is not None:
                source_generation = await self._validate_sealed_draft_commit(
                    session, task, lease, sealed_draft[1], existing=existing
                )
                if source_generation != request.sandbox_generation:
                    raise WorkspaceRunLeaseStateMismatch()
            if existing is not None:
                changes = await self._changes_for_set(session, existing.id)
                if (
                    existing.snapshot_id != request.snapshot_id
                    or existing.sandbox_generation != request.sandbox_generation
                    or request_specs != self._change_specs(changes)
                ):
                    raise WorkspaceRunLeaseStateMismatch()
                return self._to_changeset_view(existing, changes)

            if lease.state != WorkspaceRunLeaseState.ACTIVE or lease.snapshot_id is None:
                raise WorkspaceRunLeaseStateMismatch()
            if lease.snapshot_id != request.snapshot_id:
                raise WorkspaceRunLeaseStateMismatch()
            snapshot = await session.scalar(
                select(WorkspaceSnapshot).where(WorkspaceSnapshot.id == lease.snapshot_id)
            )
            binding = await self._lease_binding(session, lease)
            if (
                snapshot is None
                or snapshot.state != WorkspaceSnapshotState.COMMITTED
                or snapshot.workspace_binding_id != binding.id
                or snapshot.workspace_binding_version != binding.binding_version
            ):
                raise WorkspaceBindingChanged()
            snapshot_files = await self._snapshot_files(session, snapshot.id)
            try:
                validate_changeset_operations(request_specs, snapshot_files)
            except WorkspaceChangeSetMetadataInvalid as error:
                raise WorkspaceChangeSetInvalid() from error

            changeset = WorkspaceChangeSet(
                id=uuid4(),
                workspace_id=lease.workspace_id,
                workspace_binding_id=binding.id,
                workspace_binding_version=binding.binding_version,
                lease_id=lease.id,
                snapshot_id=snapshot.id,
                sandbox_generation=request.sandbox_generation,
                state=WorkspaceChangeSetState.STAGING,
            )
            changes = tuple(
                WorkspaceChange(
                    id=uuid4(),
                    changeset_id=changeset.id,
                    ordinal=ordinal,
                    client_operation_id=request_operation.client_operation_id,
                    kind=spec.kind,
                    relative_path=spec.relative_path,
                    casefolded_path_key=spec.casefolded_path_key,
                    baseline_sha256=spec.baseline_sha256,
                    result_sha256=spec.result_sha256,
                    result_size_bytes=spec.size_bytes,
                )
                for ordinal, (request_operation, spec) in enumerate(
                    zip(request.operations, request_specs, strict=True)
                )
            )
            session.add(changeset)
            await session.flush()
            session.add_all(changes)
            lease.state = WorkspaceRunLeaseState.STAGING
            if sealed_draft is None:
                lease.sandbox_generation = request.sandbox_generation
            await session.flush()
            if not changes:
                result, _ = await self._complete_changeset_if_uploaded(session, changeset)
                return result
            return self._to_changeset_view(changeset, changes)

    async def upload_workspace_changeset_content(
        self,
        changeset_id: UUID,
        operation_id: UUID,
        chunks: AsyncIterable[bytes],
        content_length: int,
    ) -> WorkspaceChangeSetView:
        expected_sha256, expected_size = await self._content_upload_expectation(
            changeset_id, operation_id
        )
        if content_length != expected_size:
            raise WorkspaceChangeContentInvalid()
        key = BlobStore.changeset_operation_key(changeset_id, operation_id)
        try:
            staged = await self._snapshot_capturer.blob_store.stage_async_stream(
                key,
                chunks,
                max_bytes=WorkspaceLimits().max_file_bytes,
            )
        except BlobStoreError as error:
            raise WorkspaceChangeContentInvalid() from error
        if staged.size_bytes != expected_size or staged.sha256 != expected_sha256:
            self._snapshot_capturer.blob_store.discard(staged)
            await self._mark_changeset_conflicted(changeset_id)
            raise WorkspaceChangeContentInvalid()

        promoted = False
        conflicted = False
        try:
            async with self._session_factory() as session, session.begin():
                changeset = await session.scalar(
                    select(WorkspaceChangeSet)
                    .where(WorkspaceChangeSet.id == changeset_id)
                    .with_for_update()
                )
                if changeset is None:
                    raise WorkspaceChangeSetNotFound()
                change = await session.scalar(
                    select(WorkspaceChange)
                    .where(
                        WorkspaceChange.id == operation_id,
                        WorkspaceChange.changeset_id == changeset.id,
                    )
                    .with_for_update()
                )
                if change is None:
                    raise WorkspaceChangeOperationNotFound()
                if (
                    changeset.state != WorkspaceChangeSetState.STAGING
                    or change.kind == WorkspaceChangeKind.DELETE
                    or change.result_blob_key is not None
                ):
                    raise WorkspaceChangeContentInvalid()
                self._snapshot_capturer.blob_store.promote(staged)
                promoted = True
                change.result_blob_key = key
                await session.flush()
                result, conflicted = await self._complete_changeset_if_uploaded(session, changeset)
        except Exception:
            if not promoted:
                self._snapshot_capturer.blob_store.discard(staged)
            else:
                self._snapshot_capturer.blob_store.cleanup_prefix(key)
            raise
        if conflicted:
            raise WorkspaceSyncConflict()
        return result

    async def apply_workspace_changeset(self, changeset_id: UUID) -> WorkspaceChangeSetView:
        root: Path | None = None
        workspace_id: UUID | None = None
        operations: tuple[ApplyOperation, ...] = ()
        preapply_conflict = False
        async with self._session_factory() as session, session.begin():
            changeset = await session.scalar(
                select(WorkspaceChangeSet)
                .where(WorkspaceChangeSet.id == changeset_id)
                .with_for_update()
            )
            if changeset is None:
                raise WorkspaceChangeSetNotFound()
            changes = await self._changes_for_set(session, changeset.id)
            if changeset.state == WorkspaceChangeSetState.APPLIED:
                return self._to_changeset_view(changeset, changes)
            if changeset.state != WorkspaceChangeSetState.READY:
                raise WorkspaceApplyRecoveryRequired()
            lease = await session.scalar(
                select(WorkspaceRunLease)
                .where(WorkspaceRunLease.id == changeset.lease_id)
                .with_for_update()
            )
            binding = await self._lease_binding(session, lease) if lease is not None else None
            snapshot = await session.scalar(
                select(WorkspaceSnapshot).where(WorkspaceSnapshot.id == changeset.snapshot_id)
            )
            if (
                lease is None
                or binding is None
                or snapshot is None
                or lease.state != WorkspaceRunLeaseState.STAGING
                or binding.binding_version != changeset.workspace_binding_version
            ):
                raise WorkspaceBindingChanged()
            snapshot_files = await self._snapshot_files(session, snapshot.id)
            async with workspace_file_operation_lock(session, changeset.workspace_id):
                conflicts = await asyncio.to_thread(
                    revalidate_workspace_changes,
                    Path(binding.canonical_root_private),
                    self._change_specs(changes),
                    snapshot_files,
                )
            if conflicts:
                changeset.state = WorkspaceChangeSetState.CONFLICTED
                changeset.expires_at = self._now() + _CHANGESET_RETENTION
                await session.flush()
                preapply_conflict = True
            else:
                journal = WorkspaceApplyJournal(
                    id=uuid4(),
                    changeset_id=changeset.id,
                    state=WorkspaceApplyJournalState.PREPARING,
                )
                session.add(journal)
                await session.flush()
                steps = tuple(
                    WorkspaceApplyJournalStep(
                        id=uuid4(),
                        journal_id=journal.id,
                        change_id=change.id,
                        ordinal=change.ordinal,
                        state=WorkspaceApplyJournalStepState.PREPARED,
                    )
                    for change in changes
                )
                session.add_all(steps)
                journal.state = WorkspaceApplyJournalState.APPLYING
                changeset.state = WorkspaceChangeSetState.APPLYING
                lease.state = WorkspaceRunLeaseState.APPLYING
                await session.flush()
                workspace_id = changeset.workspace_id
                root = Path(binding.canonical_root_private)
                pending_operations: list[ApplyOperation] = []
                for change in changes:
                    content = None
                    if change.result_blob_key is not None:
                        content = await asyncio.to_thread(
                            self._snapshot_capturer.blob_store.read_exact,
                            change.result_blob_key,
                            expected_size=change.result_size_bytes or 0,
                        )
                    pending_operations.append(
                        ApplyOperation(
                            ordinal=change.ordinal,
                            kind=change.kind,
                            relative_path=change.relative_path,
                            content=content,
                            baseline_sha256=change.baseline_sha256,
                            result_sha256=change.result_sha256,
                        )
                    )
                operations = tuple(pending_operations)

        if preapply_conflict:
            raise WorkspaceSyncConflict()
        assert root is not None
        assert workspace_id is not None
        apply_error: WorkspaceApplyError | None = None
        apply_cancelled = False
        result: WorkspaceChangeSetView | None = None
        async with self._session_factory() as session, session.begin():
            workspace = await session.scalar(
                select(Workspace).where(Workspace.id == workspace_id).with_for_update()
            )
            if workspace is None:
                raise WorkspaceNotFound()
            async with workspace_file_operation_lock(session, workspace_id):
                changeset = await session.scalar(
                    select(WorkspaceChangeSet)
                    .where(WorkspaceChangeSet.id == changeset_id)
                    .with_for_update()
                )
                if changeset is None:
                    raise WorkspaceChangeSetNotFound()
                committed_journal = await session.scalar(
                    select(WorkspaceApplyJournal)
                    .where(WorkspaceApplyJournal.changeset_id == changeset.id)
                    .with_for_update()
                )
                if committed_journal is None:
                    raise WorkspaceApplyRecoveryRequired()
                stored_steps = list(
                    (
                        await session.scalars(
                            select(WorkspaceApplyJournalStep)
                            .where(WorkspaceApplyJournalStep.journal_id == committed_journal.id)
                            .order_by(WorkspaceApplyJournalStep.ordinal)
                            .with_for_update()
                        )
                    ).all()
                )
                steps_by_ordinal = {step.ordinal: step for step in stored_steps}
                if any(operation.ordinal not in steps_by_ordinal for operation in operations):
                    raise WorkspaceApplyRecoveryRequired()
                for operation in operations:
                    try:
                        await _run_blocking_file_operation(
                            self._apply_executor.apply,
                            root,
                            changeset_id,
                            operation,
                        )
                    except WorkspaceApplyError as error:
                        apply_error = error
                        break
                    except asyncio.CancelledError:
                        apply_error = WorkspaceApplyError("workspace apply interrupted")
                        apply_cancelled = True
                        break
                    step = steps_by_ordinal[operation.ordinal]
                    step.state = WorkspaceApplyJournalStepState.APPLIED
                    step.completed_at = self._now()

                lease = await session.scalar(
                    select(WorkspaceRunLease)
                    .where(WorkspaceRunLease.id == changeset.lease_id)
                    .with_for_update()
                )
                if lease is None:
                    raise WorkspaceApplyRecoveryRequired()
                binding = await self._lease_binding(session, lease)
                changes = await self._changes_for_set(session, changeset.id)
                if apply_error is not None:
                    committed_journal.state = WorkspaceApplyJournalState.RECOVERY_REQUIRED
                    committed_journal.recovery_reason = str(apply_error)[:100]
                    changeset.state = WorkspaceChangeSetState.RECOVERY_REQUIRED
                    lease.state = WorkspaceRunLeaseState.RECOVERY_REQUIRED
                    await session.flush()
                else:
                    if any(
                        step.state != WorkspaceApplyJournalStepState.APPLIED
                        for step in stored_steps
                    ):
                        raise WorkspaceApplyRecoveryRequired()
                    committed_journal.state = WorkspaceApplyJournalState.COMMITTED
                    committed_journal.committed_at = self._now()
                    changeset.state = WorkspaceChangeSetState.APPLIED
                    lease.state = WorkspaceRunLeaseState.COMPLETED
                    if changes:
                        binding.workspace_revision += 1
                    await session.flush()
                    result = self._to_changeset_view(changeset, changes)

        if apply_cancelled:
            raise asyncio.CancelledError()
        if apply_error is not None:
            raise WorkspaceApplyRecoveryRequired() from apply_error
        if result is None:
            raise WorkspaceApplyRecoveryRequired()

        for operation in operations:
            try:
                async with (
                    self._session_factory() as session,
                    session.begin(),
                    workspace_file_operation_lock(session, workspace_id),
                ):
                    await _run_blocking_file_operation(
                        self._apply_executor.cleanup,
                        root,
                        changeset_id,
                        operation,
                    )
            except WorkspaceApplyError as error:
                raise WorkspaceApplyRecoveryRequired() from error
        return result

    async def recover_workspace_changeset(self, changeset_id: UUID) -> WorkspaceChangeSetView:
        """Finish committed cleanup or atomically roll back an incomplete journal."""
        root: Path | None = None
        workspace_id: UUID | None = None
        operations: tuple[ApplyOperation, ...] = ()
        committed = False
        response: WorkspaceChangeSetView | None = None
        async with self._session_factory() as session, session.begin():
            changeset = await session.scalar(
                select(WorkspaceChangeSet)
                .where(WorkspaceChangeSet.id == changeset_id)
                .with_for_update()
            )
            if changeset is None:
                raise WorkspaceChangeSetNotFound()
            journal = await session.scalar(
                select(WorkspaceApplyJournal)
                .where(WorkspaceApplyJournal.changeset_id == changeset.id)
                .with_for_update()
            )
            lease = await session.scalar(
                select(WorkspaceRunLease)
                .where(WorkspaceRunLease.id == changeset.lease_id)
                .with_for_update()
            )
            binding = await self._lease_binding(session, lease) if lease is not None else None
            if journal is None or lease is None or binding is None:
                raise WorkspaceApplyRecoveryRequired()
            if binding.binding_version != changeset.workspace_binding_version:
                raise WorkspaceBindingChanged()
            changes = await self._changes_for_set(session, changeset.id)
            pending_operations: list[ApplyOperation] = []
            for change in changes:
                content = None
                if change.result_blob_key is not None:
                    try:
                        content = await asyncio.to_thread(
                            self._snapshot_capturer.blob_store.read_exact,
                            change.result_blob_key,
                            expected_size=change.result_size_bytes or 0,
                        )
                    except BlobStoreError as error:
                        raise WorkspaceApplyRecoveryRequired() from error
                pending_operations.append(
                    ApplyOperation(
                        ordinal=change.ordinal,
                        kind=change.kind,
                        relative_path=change.relative_path,
                        content=content,
                        baseline_sha256=change.baseline_sha256,
                        result_sha256=change.result_sha256,
                    )
                )
            root = Path(binding.canonical_root_private)
            workspace_id = binding.workspace_id
            operations = tuple(pending_operations)
            committed = journal.state == WorkspaceApplyJournalState.COMMITTED
            if committed:
                if changeset.state != WorkspaceChangeSetState.APPLIED:
                    raise WorkspaceApplyRecoveryRequired()
                response = self._to_changeset_view(changeset, changes)
            else:
                state_tuple = (changeset.state, journal.state, lease.state)
                recoverable_state_tuples = {
                    (
                        WorkspaceChangeSetState.RECOVERY_REQUIRED,
                        WorkspaceApplyJournalState.RECOVERY_REQUIRED,
                        WorkspaceRunLeaseState.RECOVERY_REQUIRED,
                    ),
                    (
                        WorkspaceChangeSetState.APPLYING,
                        WorkspaceApplyJournalState.APPLYING,
                        WorkspaceRunLeaseState.APPLYING,
                    ),
                }
                if state_tuple not in recoverable_state_tuples:
                    raise WorkspaceApplyRecoveryRequired()

        assert root is not None
        assert workspace_id is not None
        if committed:
            for operation in operations:
                try:
                    async with (
                        self._session_factory() as session,
                        session.begin(),
                        workspace_file_operation_lock(session, workspace_id),
                    ):
                        await _run_blocking_file_operation(
                            self._apply_executor.cleanup,
                            root,
                            changeset_id,
                            operation,
                        )
                except WorkspaceApplyError as error:
                    raise WorkspaceApplyRecoveryRequired() from error
            assert response is not None
            return response

        recovery_error: WorkspaceApplyError | None = None
        recovery_cancelled = False
        recovered: WorkspaceChangeSetView | None = None
        async with self._session_factory() as session, session.begin():
            workspace = await session.scalar(
                select(Workspace).where(Workspace.id == workspace_id).with_for_update()
            )
            if workspace is None:
                raise WorkspaceNotFound()
            async with workspace_file_operation_lock(session, workspace_id):
                changeset = await session.scalar(
                    select(WorkspaceChangeSet)
                    .where(WorkspaceChangeSet.id == changeset_id)
                    .with_for_update()
                )
                journal = await session.scalar(
                    select(WorkspaceApplyJournal)
                    .where(WorkspaceApplyJournal.changeset_id == changeset_id)
                    .with_for_update()
                )
                lease = await session.scalar(
                    select(WorkspaceRunLease)
                    .join(WorkspaceChangeSet, WorkspaceChangeSet.lease_id == WorkspaceRunLease.id)
                    .where(WorkspaceChangeSet.id == changeset_id)
                    .with_for_update()
                )
                if changeset is None or journal is None or lease is None:
                    raise WorkspaceApplyRecoveryRequired()
                state_tuple = (changeset.state, journal.state, lease.state)
                recoverable_state_tuples = {
                    (
                        WorkspaceChangeSetState.RECOVERY_REQUIRED,
                        WorkspaceApplyJournalState.RECOVERY_REQUIRED,
                        WorkspaceRunLeaseState.RECOVERY_REQUIRED,
                    ),
                    (
                        WorkspaceChangeSetState.APPLYING,
                        WorkspaceApplyJournalState.APPLYING,
                        WorkspaceRunLeaseState.APPLYING,
                    ),
                }
                if state_tuple not in recoverable_state_tuples:
                    raise WorkspaceApplyRecoveryRequired()
                steps = list(
                    (
                        await session.scalars(
                            select(WorkspaceApplyJournalStep)
                            .where(WorkspaceApplyJournalStep.journal_id == journal.id)
                            .with_for_update()
                        )
                    ).all()
                )
                for operation in reversed(operations):
                    try:
                        await _run_blocking_file_operation(
                            self._apply_executor.rollback,
                            root,
                            changeset_id,
                            operation,
                        )
                    except WorkspaceApplyError as error:
                        recovery_error = error
                        break
                    except asyncio.CancelledError:
                        recovery_error = WorkspaceApplyError("workspace rollback interrupted")
                        recovery_cancelled = True
                        break
                if recovery_error is not None:
                    changeset.state = WorkspaceChangeSetState.RECOVERY_REQUIRED
                    journal.state = WorkspaceApplyJournalState.RECOVERY_REQUIRED
                    journal.recovery_reason = str(recovery_error)[:100]
                    lease.state = WorkspaceRunLeaseState.RECOVERY_REQUIRED
                else:
                    now = self._now()
                    for step in steps:
                        step.state = WorkspaceApplyJournalStepState.ROLLED_BACK
                        step.completed_at = now
                    journal.state = WorkspaceApplyJournalState.RECOVERED
                    journal.recovered_at = now
                    journal.recovery_reason = None
                    changeset.state = WorkspaceChangeSetState.ABANDONED
                    changeset.expires_at = None
                    lease.state = WorkspaceRunLeaseState.ABORTED
                    lease.heartbeat_deadline = None
                    changes = await self._changes_for_set(session, changeset.id)
                    recovered = self._to_changeset_view(changeset, changes)
                await session.flush()
        if recovery_error is not None:
            if recovery_cancelled:
                raise asyncio.CancelledError()
            raise WorkspaceApplyRecoveryRequired() from recovery_error
        if recovered is None:
            raise WorkspaceApplyRecoveryRequired()
        return recovered

    async def abandon_workspace_changeset(self, changeset_id: UUID) -> WorkspaceChangeSetView:
        """Discard only private staged result blobs and release this exact Workspace lease."""
        async with self._session_factory() as session, session.begin():
            changeset = await session.scalar(
                select(WorkspaceChangeSet)
                .where(WorkspaceChangeSet.id == changeset_id)
                .with_for_update()
            )
            if changeset is None:
                raise WorkspaceChangeSetNotFound()
            changes = await self._changes_for_set(session, changeset.id)
            if changeset.state == WorkspaceChangeSetState.ABANDONED:
                return self._to_changeset_view(changeset, changes)
            if changeset.state not in {
                WorkspaceChangeSetState.STAGING,
                WorkspaceChangeSetState.READY,
                WorkspaceChangeSetState.CONFLICTED,
            }:
                raise WorkspaceChangeSetInvalid()
            lease = await session.scalar(
                select(WorkspaceRunLease)
                .where(WorkspaceRunLease.id == changeset.lease_id)
                .with_for_update()
            )
            if lease is None or lease.snapshot_id is None:
                raise WorkspaceRunLeaseStateMismatch()
            try:
                await asyncio.to_thread(
                    self._snapshot_capturer.blob_store.cleanup_prefix,
                    f"workspace-sync/changesets/{changeset.id}",
                )
            except BlobStoreError as error:
                raise WorkspaceChangeSetInvalid() from error
            changeset.state = WorkspaceChangeSetState.ABANDONED
            changeset.expires_at = None
            lease.state = WorkspaceRunLeaseState.ABORTED
            lease.heartbeat_deadline = None
            await session.flush()
            return self._to_changeset_view(changeset, changes)

    async def export_workspace_changeset(self, changeset_id: UUID) -> tuple[bytes, str]:
        """Return a bounded archive containing no local paths or caller-controlled file names."""
        archive_payload: tuple[bytes, str] | None = None
        expired = False
        async with self._session_factory() as session, session.begin():
            changeset = await session.scalar(
                select(WorkspaceChangeSet)
                .where(WorkspaceChangeSet.id == changeset_id)
                .with_for_update()
            )
            if changeset is None:
                raise WorkspaceChangeSetNotFound()
            if self._expire_changeset_if_due(changeset):
                lease = await session.scalar(
                    select(WorkspaceRunLease)
                    .where(WorkspaceRunLease.id == changeset.lease_id)
                    .with_for_update()
                )
                if lease is not None and lease.snapshot_id is not None:
                    lease.state = WorkspaceRunLeaseState.ABORTED
                    lease.heartbeat_deadline = None
                expired = True
            elif changeset.state not in {
                WorkspaceChangeSetState.READY,
                WorkspaceChangeSetState.CONFLICTED,
            }:
                raise WorkspaceChangeSetInvalid()
            else:
                changes = await self._changes_for_set(session, changeset.id)
                contents: dict[UUID, bytes] = {}
                total_size = 0
                for change in changes:
                    if change.kind == WorkspaceChangeKind.DELETE:
                        continue
                    if (
                        change.result_blob_key is None
                        or change.result_size_bytes is None
                        or change.result_sha256 is None
                    ):
                        raise WorkspaceChangeSetInvalid()
                    total_size += change.result_size_bytes
                    try:
                        WorkspaceLimits().validate_snapshot_size(total_size)
                        content = await asyncio.to_thread(
                            self._snapshot_capturer.blob_store.read_exact,
                            change.result_blob_key,
                            expected_size=change.result_size_bytes,
                        )
                    except (BlobStoreError, ValueError) as error:
                        raise WorkspaceChangeSetInvalid() from error
                    if sha256(content).hexdigest() != change.result_sha256:
                        raise WorkspaceChangeSetInvalid()
                    contents[change.id] = content

                archive = io.BytesIO()
                manifest_operations: list[dict[str, object]] = []
                with ZipFile(archive, mode="w", compression=ZIP_STORED) as zip_file:
                    for change in changes:
                        operation: dict[str, object] = {
                            "kind": str(change.kind),
                            "relativePath": change.relative_path,
                        }
                        if change.kind != WorkspaceChangeKind.DELETE:
                            # Changeset paths have already passed the API-owned
                            # relative-path policy. Keep the user's portable
                            # workspace layout in an explicit archive root, while
                            # never serializing a canonical host root.
                            archive_path = f"workspace/{change.relative_path}"
                            operation.update(
                                {
                                    "archivePath": archive_path,
                                    "resultSha256": change.result_sha256,
                                    "sizeBytes": change.result_size_bytes,
                                }
                            )
                        manifest_operations.append(operation)
                    manifest = {
                        "schemaVersion": 1,
                        "changesetId": str(changeset.id),
                        "snapshotId": str(changeset.snapshot_id),
                        "operations": manifest_operations,
                    }
                    zip_file.writestr(
                        "changeset.json",
                        json.dumps(manifest, separators=(",", ":"), sort_keys=True).encode("utf-8"),
                    )
                    for change in changes:
                        if change.kind != WorkspaceChangeKind.DELETE:
                            zip_file.writestr(
                                f"workspace/{change.relative_path}", contents[change.id]
                            )
                archive_payload = (
                    archive.getvalue(),
                    f"workspace-changeset-{changeset.id}.zip",
                )
        if expired:
            raise WorkspaceChangeSetInvalid()
        assert archive_payload is not None
        return archive_payload

    async def create_managed(self, request: WorkspaceCreate) -> WorkspaceView:
        workspace_id = uuid4()
        binding_id = uuid4()
        root = self._path_policy.allocate_managed_root(self._data_dir, workspace_id)
        root.private_path.mkdir(parents=True, exist_ok=False)
        try:
            async with self._session_factory() as session, session.begin():
                workspace = Workspace(
                    id=workspace_id,
                    name=request.name or "",
                    kind=request.kind,
                    primary_workspace_binding_id=binding_id,
                )
                binding = WorkspaceBinding(
                    id=binding_id,
                    workspace_id=workspace_id,
                    kind=request.kind,
                    canonical_root_private=str(root.private_path),
                    canonical_root_key_private=root.private_key,
                    display_name=root.display_name,
                    binding_version=1,
                )
                session.add_all((workspace, binding))
                await session.flush()
                response = self._to_view(workspace, binding)
            return response
        except Exception:
            root.private_path.rmdir()
            root.private_path.parent.rmdir()
            raise

    async def create_workspace_intent(self, selected_path: str) -> WorkspaceFolderIntentSummary:
        root = self._path_policy.canonicalize_selected_directory(selected_path)
        now = self._now()
        intent = WorkspaceFolderIntent(
            id=uuid4(),
            canonical_root_private=str(root.private_path),
            canonical_root_key_private=root.private_key,
            display_name=root.display_name,
            expires_at=now + self._workspace_intent_ttl,
        )
        async with self._session_factory() as session, session.begin():
            session.add(intent)
            await session.flush()
            return WorkspaceFolderIntentSummary(
                id=intent.id,
                display_name=intent.display_name,
                display_path=root.display_path,
                expires_at=intent.expires_at,
            )

    async def create_linked(self, request: WorkspaceCreate) -> WorkspaceView:
        workspace_intent_id = request.workspace_intent_id
        if workspace_intent_id is None:
            raise ValueError("linked workspaces require a workspace intent")

        canonical_root_key: str | None = None
        try:
            async with self._session_factory() as session, session.begin():
                intent = await session.scalar(
                    select(WorkspaceFolderIntent)
                    .where(WorkspaceFolderIntent.id == workspace_intent_id)
                    .with_for_update()
                )
                if intent is None or is_workspace_intent_expired(intent.expires_at, self._now()):
                    raise WorkspaceIntentExpired()
                if intent.consumed_at is not None:
                    raise WorkspaceIntentConsumed()

                canonical_root_key = intent.canonical_root_key_private
                existing_workspace_id = await self._current_workspace_for_root(
                    session, canonical_root_key
                )
                if existing_workspace_id is not None:
                    raise WorkspaceRootAlreadyBound(existing_workspace_id)

                workspace = Workspace(
                    id=uuid4(),
                    name=request.name or intent.display_name,
                    kind=request.kind,
                    primary_workspace_binding_id=uuid4(),
                )
                binding = WorkspaceBinding(
                    id=workspace.primary_workspace_binding_id,
                    workspace_id=workspace.id,
                    kind=request.kind,
                    canonical_root_private=intent.canonical_root_private,
                    canonical_root_key_private=canonical_root_key,
                    display_name=intent.display_name,
                    binding_version=1,
                )
                intent.consumed_at = self._now()
                session.add_all((workspace, binding))
                await session.flush()
                return self._to_view(workspace, binding)
        except IntegrityError as error:
            if self._constraint_name(error) != "workspace_bindings_one_current_root_unique":
                raise
            if canonical_root_key is None:
                raise
            existing_workspace_id = await self._current_workspace_for_root_in_new_session(
                canonical_root_key
            )
            if existing_workspace_id is None:
                raise
            raise WorkspaceRootAlreadyBound(existing_workspace_id) from error

    async def relink(self, workspace_id: UUID, request: WorkspaceRelink) -> WorkspaceView:
        canonical_root_key: str | None = None
        try:
            async with self._session_factory() as session, session.begin():
                workspace = await session.scalar(
                    select(Workspace).where(Workspace.id == workspace_id).with_for_update()
                )
                if workspace is None:
                    raise WorkspaceNotFound()
                if workspace.status == WorkspaceStatus.ARCHIVED:
                    raise WorkspaceArchived(workspace.id)

                old_binding = await session.scalar(
                    select(WorkspaceBinding)
                    .where(
                        WorkspaceBinding.id == workspace.primary_workspace_binding_id,
                        WorkspaceBinding.workspace_id == workspace.id,
                    )
                    .with_for_update()
                )
                if old_binding is None:
                    raise WorkspaceNotFound()

                managed_recovery = (
                    workspace.kind == WorkspaceKind.MANAGED
                    and workspace.status == WorkspaceStatus.UNAVAILABLE
                    and old_binding.status
                    in {
                        WorkspaceBindingStatus.MISSING,
                        WorkspaceBindingStatus.UNAVAILABLE,
                        WorkspaceBindingStatus.CHANGED,
                    }
                )
                if workspace.kind != WorkspaceKind.LINKED and not managed_recovery:
                    raise WorkspaceKindMismatch(workspace.id)

                intent = await session.scalar(
                    select(WorkspaceFolderIntent)
                    .where(WorkspaceFolderIntent.id == request.workspace_intent_id)
                    .with_for_update()
                )
                if intent is None or is_workspace_intent_expired(intent.expires_at, self._now()):
                    raise WorkspaceIntentExpired()
                if intent.consumed_at is not None:
                    raise WorkspaceIntentConsumed()

                canonical_root_key = intent.canonical_root_key_private
                existing_workspace_id = await self._current_workspace_for_root(
                    session, canonical_root_key
                )
                if existing_workspace_id is not None:
                    raise WorkspaceRootAlreadyBound(existing_workspace_id)

                await self._invalidate_unresolved_leases(session, workspace.id)
                old_binding.status = WorkspaceBindingStatus.REVOKED
                await session.flush()
                binding = WorkspaceBinding(
                    id=uuid4(),
                    workspace_id=workspace.id,
                    kind=WorkspaceKind.LINKED,
                    canonical_root_private=intent.canonical_root_private,
                    canonical_root_key_private=canonical_root_key,
                    display_name=intent.display_name,
                    binding_version=old_binding.binding_version + 1,
                )
                if managed_recovery:
                    workspace.kind = WorkspaceKind.LINKED
                workspace.primary_workspace_binding_id = binding.id
                workspace.status = WorkspaceStatus.ACTIVE
                intent.consumed_at = self._now()
                session.add(binding)
                await session.flush()
                await session.refresh(workspace)
                return self._to_view(workspace, binding)
        except IntegrityError as error:
            if self._constraint_name(error) != "workspace_bindings_one_current_root_unique":
                raise
            if canonical_root_key is None:
                raise
            existing_workspace_id = await self._current_workspace_for_root_in_new_session(
                canonical_root_key
            )
            if existing_workspace_id is None:
                raise
            raise WorkspaceRootAlreadyBound(existing_workspace_id) from error

    async def list(
        self, include_archived: bool = False, include_unlisted: bool = False
    ) -> list[WorkspaceView]:
        statement = self._workspace_binding_statement().order_by(
            Workspace.sort_order, Workspace.created_at
        )
        if not include_archived:
            statement = statement.where(Workspace.status != WorkspaceStatus.ARCHIVED)
        if not include_unlisted:
            statement = statement.where(Workspace.is_listed.is_(True))

        async with self._session_factory() as session:
            result = await session.execute(statement)
            return [self._to_view(workspace, binding) for workspace, binding in result.tuples()]

    async def get(self, workspace_id: UUID) -> WorkspaceView:
        return await self.refresh_availability(workspace_id)

    async def display(self, workspace_id: UUID) -> WorkspaceDisplayView:
        async with self._session_factory() as session:
            workspace, binding = await self._get_workspace_and_binding(session, workspace_id)
            return WorkspaceDisplayView(
                workspace_id=workspace.id,
                workspace_binding_version=binding.binding_version,
                display_path=binding.canonical_root_private,
            )

    async def refresh_availability(self, workspace_id: UUID) -> WorkspaceView:
        """Refresh only the current root's directory metadata for a selected Workspace."""
        async with self._session_factory() as session:
            async with session.begin():
                workspace, binding = await self._get_workspace_and_binding(session, workspace_id)
                if workspace.status == WorkspaceStatus.ARCHIVED:
                    return self._to_view(workspace, binding)

                root_is_available = self._workspace_availability_probe(
                    Path(binding.canonical_root_private)
                )
                workspace.status = (
                    WorkspaceStatus.ACTIVE if root_is_available else WorkspaceStatus.UNAVAILABLE
                )
                binding.status = (
                    WorkspaceBindingStatus.ACTIVE
                    if root_is_available
                    else WorkspaceBindingStatus.MISSING
                )
                await session.flush()
                await session.refresh(workspace)
                response = self._to_view(workspace, binding)
            return response

    async def get_runtime_binding(
        self,
        workspace_id: UUID,
        binding_version: int,
    ) -> RuntimeBindingView:
        async with self._session_factory() as session, session.begin():
            workspace, binding = await self._get_workspace_and_binding(session, workspace_id)
            if workspace.status == WorkspaceStatus.ARCHIVED:
                raise WorkspaceArchived(workspace.id)

            root_is_available = self._workspace_availability_probe(
                Path(binding.canonical_root_private)
            )
            workspace.status = (
                WorkspaceStatus.ACTIVE if root_is_available else WorkspaceStatus.UNAVAILABLE
            )
            binding.status = (
                WorkspaceBindingStatus.ACTIVE
                if root_is_available
                else WorkspaceBindingStatus.MISSING
            )
            await session.flush()
            await session.refresh(workspace)
            current_version = binding.binding_version
            current_status = workspace.status
            current_binding_status = binding.status
            sync_policy_version = binding.sync_policy_version

        if binding_version != current_version:
            raise WorkspaceBindingChanged()
        if (
            current_status != WorkspaceStatus.ACTIVE
            or current_binding_status != WorkspaceBindingStatus.ACTIVE
        ):
            raise WorkspaceUnavailable(workspace_id)
        return RuntimeBindingView(
            workspace_id=workspace_id,
            workspace_binding_version=current_version,
            workspace_status=WorkspaceStatus.ACTIVE,
            binding_availability="available",
            sync_policy_version=sync_policy_version,
        )

    @staticmethod
    def _is_preparing_lease_for_binding(
        lease: WorkspaceRunLease | None,
        workspace: Workspace,
        binding: WorkspaceBinding,
    ) -> bool:
        return (
            lease is not None
            and lease.workspace_id == workspace.id
            and lease.workspace_binding_id == binding.id
            and lease.workspace_binding_version == binding.binding_version
            and lease.state == WorkspaceRunLeaseState.PREPARING
            and lease.snapshot_id is None
        )

    async def patch(self, workspace_id: UUID, request: WorkspacePatch) -> WorkspaceView:
        async with self._session_factory() as session, session.begin():
            workspace, binding = await self._get_workspace_and_binding(session, workspace_id)
            if workspace.status == WorkspaceStatus.ARCHIVED:
                if request.archive is True:
                    return self._to_view(workspace, binding)
                raise WorkspaceArchived(workspace.id)

            if request.archive is True:
                await self._invalidate_unresolved_leases(session, workspace.id)
                workspace.status = WorkspaceStatus.ARCHIVED
            if request.name is not None:
                workspace.name = request.name
            if request.is_listed is not None:
                workspace.is_listed = request.is_listed
            if request.sort_order is not None:
                workspace.sort_order = request.sort_order

            await session.flush()
            await session.refresh(workspace)
            return self._to_view(workspace, binding)

    @staticmethod
    def _workspace_binding_statement() -> Select[tuple[Workspace, WorkspaceBinding]]:
        return select(Workspace, WorkspaceBinding).join(
            WorkspaceBinding,
            and_(
                WorkspaceBinding.id == Workspace.primary_workspace_binding_id,
                WorkspaceBinding.workspace_id == Workspace.id,
            ),
        )

    async def _get_workspace_and_binding(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        *,
        for_update: bool = False,
    ) -> tuple[Workspace, WorkspaceBinding]:
        statement = self._workspace_binding_statement().where(Workspace.id == workspace_id)
        if for_update:
            statement = statement.with_for_update()
        result = await session.execute(statement)
        row = result.tuples().one_or_none()
        if row is None:
            raise WorkspaceNotFound()
        return row[0], row[1]

    async def _require_current_active_binding(
        self,
        session: AsyncSession,
        workspace: Workspace,
        binding: WorkspaceBinding,
        requested_binding_version: int,
    ) -> None:
        if workspace.status == WorkspaceStatus.ARCHIVED:
            raise WorkspaceArchived(workspace.id)
        if requested_binding_version != binding.binding_version:
            raise WorkspaceBindingChanged()

        root_is_available = self._workspace_availability_probe(Path(binding.canonical_root_private))
        workspace.status = (
            WorkspaceStatus.ACTIVE if root_is_available else WorkspaceStatus.UNAVAILABLE
        )
        binding.status = (
            WorkspaceBindingStatus.ACTIVE if root_is_available else WorkspaceBindingStatus.MISSING
        )
        await session.flush()
        if not root_is_available:
            raise WorkspaceUnavailable(workspace.id)

    async def _get_idempotent_lease(
        self,
        workspace_id: UUID,
        request: WorkspaceRunLeaseAcquire,
    ) -> tuple[WorkspaceRunLease, WorkspaceBinding] | None:
        async with self._session_factory() as session:
            result = await session.execute(
                select(WorkspaceRunLease, WorkspaceBinding)
                .join(
                    WorkspaceBinding,
                    WorkspaceBinding.id == WorkspaceRunLease.workspace_binding_id,
                )
                .where(
                    WorkspaceRunLease.workspace_id == workspace_id,
                    WorkspaceRunLease.thread_id == request.thread_id,
                    WorkspaceRunLease.run_id == request.run_id,
                    WorkspaceRunLease.workspace_binding_version
                    == request.workspace_binding_version,
                )
            )
            row = result.tuples().one_or_none()
        return row

    async def _lease_binding(
        self,
        session: AsyncSession,
        lease: WorkspaceRunLease,
    ) -> WorkspaceBinding:
        binding = await session.scalar(
            select(WorkspaceBinding).where(WorkspaceBinding.id == lease.workspace_binding_id)
        )
        if binding is None:
            raise WorkspaceBindingChanged()
        return binding

    async def _terminate_workspace_run_lease(
        self,
        lease_id: UUID,
        target_state: WorkspaceRunLeaseState,
    ) -> WorkspaceRunLeaseView:
        async with self._session_factory() as session, session.begin():
            lease = await session.scalar(
                select(WorkspaceRunLease).where(WorkspaceRunLease.id == lease_id).with_for_update()
            )
            if lease is None:
                raise WorkspaceRunLeaseNotFound()
            binding = await self._lease_binding(session, lease)
            if lease.state == target_state:
                return self._to_run_lease_view(lease, binding)
            if lease.state in {
                WorkspaceRunLeaseState.COMPLETED,
                WorkspaceRunLeaseState.ABORTED,
                WorkspaceRunLeaseState.APPLYING,
                WorkspaceRunLeaseState.RECOVERY_REQUIRED,
            }:
                raise WorkspaceRunLeaseStateMismatch()
            lease.state = target_state
            lease.heartbeat_deadline = None
            await session.flush()
            return self._to_run_lease_view(lease, binding)

    async def _invalidate_unresolved_leases(
        self,
        session: AsyncSession,
        workspace_id: UUID,
    ) -> None:
        leases = list(
            (
                await session.scalars(
                    select(WorkspaceRunLease)
                    .where(
                        WorkspaceRunLease.workspace_id == workspace_id,
                        WorkspaceRunLease.state.not_in(
                            _TERMINAL_LEASE_STATES
                            | {
                                WorkspaceRunLeaseState.INTERRUPTED,
                                WorkspaceRunLeaseState.RECOVERY_REQUIRED,
                            }
                        ),
                    )
                    .with_for_update()
                )
            ).all()
        )
        for lease in leases:
            if lease.snapshot_id is not None:
                lease.state = WorkspaceRunLeaseState.INTERRUPTED

    @staticmethod
    def _to_run_lease_view(
        lease: WorkspaceRunLease,
        binding: WorkspaceBinding,
    ) -> WorkspaceRunLeaseView:
        return WorkspaceRunLeaseView(
            lease_id=lease.id,
            workspace_id=lease.workspace_id,
            thread_id=lease.thread_id,
            run_id=lease.run_id,
            workspace_binding_version=lease.workspace_binding_version,
            workspace_revision=binding.workspace_revision,
            sync_policy_version=binding.sync_policy_version,
            state=lease.state,
            heartbeat_deadline=lease.heartbeat_deadline,
            sandbox_generation=lease.sandbox_generation,
        )

    @staticmethod
    def _to_snapshot_view(snapshot: WorkspaceSnapshot) -> WorkspaceSnapshotView:
        return WorkspaceSnapshotView(
            snapshot_id=snapshot.id,
            workspace_id=snapshot.workspace_id,
            workspace_binding_version=snapshot.workspace_binding_version,
            workspace_revision=snapshot.workspace_revision,
            sync_policy_version=snapshot.sync_policy_version,
            state=snapshot.state,
            manifest_digest=snapshot.manifest_digest,
        )

    async def _validate_sealed_draft_commit(
        self,
        session: AsyncSession,
        task: WorkspaceTask,
        lease: WorkspaceRunLease,
        reference: WorkspaceTaskDraftReference,
        *,
        existing: WorkspaceChangeSet | None,
    ) -> int:
        """Prove sealed bytes' origin; never claim a sandbox for the new apply lease."""
        stage = await session.scalar(
            select(WorkspaceTaskOverlayStage)
            .where(
                WorkspaceTaskOverlayStage.task_id == task.id,
                WorkspaceTaskOverlayStage.logical_run_id == reference.logical_run_id,
                WorkspaceTaskOverlayStage.interrupt_id == reference.interrupt_id,
                WorkspaceTaskOverlayStage.expected_overlay_version == reference.overlay_version - 1,
            )
            .with_for_update()
        )
        if (
            reference.task_id != task.id
            or stage is None
            or stage.state != WorkspaceTaskOverlayStageState.SEALED
            or stage.sealed_at is None
            or stage.lease_id is None
        ):
            raise WorkspaceTaskOverlayStageNotFound()
        leases = tuple(
            (
                await session.scalars(
                    select(WorkspaceRunLease)
                    .where(
                        WorkspaceRunLease.workspace_id == task.workspace_id,
                        WorkspaceRunLease.thread_id == task.thread_id,
                        WorkspaceRunLease.workspace_binding_id == task.workspace_binding_id,
                        WorkspaceRunLease.workspace_binding_version
                        == task.workspace_binding_version,
                    )
                    .with_for_update()
                )
            ).all()
        )
        source = next((item for item in leases if item.id == stage.lease_id), None)
        if (
            source is None
            or source.id == lease.id
            or source.state != WorkspaceRunLeaseState.INTERRUPTED
            or source.snapshot_id is None
            or source.sandbox_generation is None
            or source.sandbox_generation <= 0
            or source.created_at > stage.sealed_at
            or lease.id not in {item.id for item in leases}
            or lease.sandbox_generation is not None
            or lease.created_at < stage.sealed_at
            or any(
                item.id != lease.id
                and item.state
                not in {
                    WorkspaceRunLeaseState.INTERRUPTED,
                    WorkspaceRunLeaseState.COMPLETED,
                    WorkspaceRunLeaseState.ABORTED,
                }
                for item in leases
            )
        ):
            raise WorkspaceRunLeaseStateMismatch()
        snapshots = tuple(
            (
                await session.scalars(
                    select(WorkspaceSnapshot).where(
                        WorkspaceSnapshot.id.in_([source.snapshot_id, lease.snapshot_id]),
                        WorkspaceSnapshot.workspace_id == task.workspace_id,
                        WorkspaceSnapshot.workspace_binding_id == task.workspace_binding_id,
                        WorkspaceSnapshot.workspace_binding_version
                        == task.workspace_binding_version,
                        WorkspaceSnapshot.state == WorkspaceSnapshotState.COMMITTED,
                    )
                )
            ).all()
        )
        by_id = {snapshot.id: snapshot for snapshot in snapshots}
        current_snapshot = by_id.get(lease.snapshot_id) if lease.snapshot_id is not None else None
        if (
            source.snapshot_id not in by_id
            or current_snapshot is None
            or current_snapshot.created_at < stage.sealed_at
            or by_id[source.snapshot_id].created_at > stage.sealed_at
        ):
            raise WorkspaceSnapshotNotFound()
        changesets = tuple(
            (
                await session.scalars(
                    select(WorkspaceChangeSet)
                    .where(WorkspaceChangeSet.lease_id.in_([item.id for item in leases]))
                    .with_for_update()
                )
            ).all()
        )
        if any(
            item.lease_id != lease.id
            and (
                item.lease_id == source.id
                or item.state
                not in {
                    WorkspaceChangeSetState.APPLIED,
                    WorkspaceChangeSetState.ABANDONED,
                    WorkspaceChangeSetState.EXPIRED,
                }
            )
            for item in changesets
        ):
            raise WorkspaceTaskStageConflict()
        entries = await self._task_overlay_entries(session, task.id)
        applied_receipt = (
            existing is not None
            and existing.state == WorkspaceChangeSetState.APPLIED
            and not entries
            and task.overlay_version == reference.overlay_version + 1
        )
        if not applied_receipt and (
            task.overlay_version != reference.overlay_version
            or task.base_snapshot_id != current_snapshot.id
        ):
            raise WorkspaceTaskVersionMismatch()
        if existing is None:
            if lease.state != WorkspaceRunLeaseState.ACTIVE:
                raise WorkspaceRunLeaseStateMismatch()
        elif (
            existing.snapshot_id != current_snapshot.id
            or existing.sandbox_generation != source.sandbox_generation
            or existing.state
            not in {
                WorkspaceChangeSetState.STAGING,
                WorkspaceChangeSetState.READY,
                WorkspaceChangeSetState.CONFLICTED,
                WorkspaceChangeSetState.APPLIED,
            }
            or lease.state
            != (
                WorkspaceRunLeaseState.COMPLETED
                if existing.state == WorkspaceChangeSetState.APPLIED
                else WorkspaceRunLeaseState.STAGING
            )
        ):
            raise WorkspaceRunLeaseStateMismatch()
        return source.sandbox_generation

    async def _validate_task_draft(
        self,
        session: AsyncSession,
        task: WorkspaceTask,
        reference: WorkspaceTaskDraftReference,
    ) -> WorkspaceTaskOverlayStage:
        stage = await session.scalar(
            select(WorkspaceTaskOverlayStage).where(
                WorkspaceTaskOverlayStage.task_id == reference.task_id,
                WorkspaceTaskOverlayStage.logical_run_id == reference.logical_run_id,
                WorkspaceTaskOverlayStage.interrupt_id == reference.interrupt_id,
            )
        )
        if (
            stage is None
            or reference.task_id != task.id
            or stage.task_id != task.id
            or stage.logical_run_id != reference.logical_run_id
            or stage.interrupt_id != reference.interrupt_id
            or stage.state != WorkspaceTaskOverlayStageState.SEALED
            or stage.expected_overlay_version + 1 != reference.overlay_version
            or task.overlay_version != reference.overlay_version
        ):
            raise WorkspaceTaskOverlayStageNotFound()
        return stage

    async def _lock_workspace_task(
        self,
        session: AsyncSession,
        task_id: UUID,
    ) -> tuple[WorkspaceTask, Workspace, WorkspaceBinding]:
        workspace_id = await session.scalar(
            select(WorkspaceTask.workspace_id).where(WorkspaceTask.id == task_id)
        )
        if not isinstance(workspace_id, UUID):
            raise WorkspaceTaskNotFound()
        workspace, binding = await self._get_workspace_and_binding(
            session, workspace_id, for_update=True
        )
        task = await session.scalar(
            select(WorkspaceTask).where(WorkspaceTask.id == task_id).with_for_update()
        )
        if task is None:
            raise WorkspaceTaskNotFound()
        return task, workspace, binding

    async def _validate_workspace_task(
        self,
        session: AsyncSession,
        task: WorkspaceTask,
        workspace: Workspace,
        binding: WorkspaceBinding,
        now: datetime,
    ) -> None:
        if task.expires_at <= now:
            raise WorkspaceTaskExpired()
        if (
            task.workspace_id != workspace.id
            or task.workspace_binding_id != binding.id
            or task.workspace_binding_version != binding.binding_version
        ):
            raise WorkspaceBindingChanged()
        await self._require_current_active_binding(
            session,
            workspace,
            binding,
            task.workspace_binding_version,
        )

    async def _task_base_snapshot(
        self,
        session: AsyncSession,
        task: WorkspaceTask,
    ) -> WorkspaceSnapshot:
        if task.base_snapshot_id is None:
            raise WorkspaceSnapshotNotFound()
        snapshot = await session.scalar(
            select(WorkspaceSnapshot).where(
                WorkspaceSnapshot.id == task.base_snapshot_id,
                WorkspaceSnapshot.workspace_id == task.workspace_id,
                WorkspaceSnapshot.workspace_binding_id == task.workspace_binding_id,
                WorkspaceSnapshot.workspace_binding_version == task.workspace_binding_version,
                WorkspaceSnapshot.state == WorkspaceSnapshotState.COMMITTED,
            )
        )
        if snapshot is None:
            raise WorkspaceSnapshotNotFound()
        return snapshot

    async def _task_overlay_entries(
        self,
        session: AsyncSession,
        task_id: UUID,
        *,
        for_update: bool = False,
    ) -> tuple[WorkspaceTaskOverlayEntry, ...]:
        statement = (
            select(WorkspaceTaskOverlayEntry)
            .where(WorkspaceTaskOverlayEntry.task_id == task_id)
            .order_by(WorkspaceTaskOverlayEntry.relative_path)
        )
        if for_update:
            statement = statement.with_for_update()
        return tuple((await session.scalars(statement)).all())

    async def _task_overlay_stage_operations(
        self,
        session: AsyncSession,
        stage_id: UUID,
        *,
        for_update: bool = False,
    ) -> tuple[WorkspaceTaskOverlayStageOperation, ...]:
        statement = (
            select(WorkspaceTaskOverlayStageOperation)
            .where(WorkspaceTaskOverlayStageOperation.stage_id == stage_id)
            .order_by(WorkspaceTaskOverlayStageOperation.ordinal)
        )
        if for_update:
            statement = statement.with_for_update()
        return tuple((await session.scalars(statement)).all())

    async def _task_file_refs(
        self,
        session: AsyncSession,
        task: WorkspaceTask,
        snapshot: WorkspaceSnapshot,
    ) -> tuple[tuple[WorkspaceTaskFileEntryView, str], ...]:
        snapshot_entries = await session.scalars(
            select(WorkspaceSnapshotEntry)
            .where(WorkspaceSnapshotEntry.snapshot_id == snapshot.id)
            .order_by(WorkspaceSnapshotEntry.ordinal)
        )
        by_path: dict[str, tuple[WorkspaceTaskFileEntryView, str]] = {}
        for entry in snapshot_entries:
            if entry.blob_key is None:
                raise WorkspaceSnapshotEntryNotFound()
            by_path[entry.relative_path] = (
                WorkspaceTaskFileEntryView(
                    entry_id=entry.id,
                    relative_path=entry.relative_path,
                    size_bytes=entry.size_bytes,
                    sha256=entry.sha256,
                ),
                entry.blob_key,
            )
        overlay_entries = await self._task_overlay_entries(session, task.id)
        for overlay_entry in overlay_entries:
            if overlay_entry.change_kind == WorkspaceChangeKind.DELETE:
                by_path.pop(overlay_entry.relative_path, None)
                continue
            if (
                overlay_entry.blob_key is None
                or overlay_entry.result_sha256 is None
                or overlay_entry.result_size_bytes is None
            ):
                raise WorkspaceChangeContentInvalid()
            by_path[overlay_entry.relative_path] = (
                WorkspaceTaskFileEntryView(
                    entry_id=overlay_entry.id,
                    relative_path=overlay_entry.relative_path,
                    size_bytes=overlay_entry.result_size_bytes,
                    sha256=overlay_entry.result_sha256,
                ),
                overlay_entry.blob_key,
            )
        return tuple(by_path[path] for path in sorted(by_path))

    @staticmethod
    def _task_overlay_entry_spec(entry: WorkspaceTaskOverlayEntry) -> TaskOverlayEntrySpec:
        return TaskOverlayEntrySpec(
            kind=WorkspaceChangeKind(entry.change_kind),
            relative_path=entry.relative_path,
            baseline_sha256=entry.baseline_sha256,
            result_sha256=entry.result_sha256,
            size_bytes=entry.result_size_bytes,
            blob_key=entry.blob_key,
        )

    @staticmethod
    def _task_stage_operation_spec(
        operation: WorkspaceTaskOverlayStageOperation,
    ) -> WorkspaceChangeSpec:
        return WorkspaceChangeSpec(
            kind=operation.kind,
            relative_path=operation.relative_path,
            baseline_sha256=operation.baseline_sha256,
            result_sha256=operation.result_sha256,
            size_bytes=operation.result_size_bytes,
        )

    @staticmethod
    def _to_task_overlay_stage_view(
        stage: WorkspaceTaskOverlayStage,
        operations: tuple[WorkspaceTaskOverlayStageOperation, ...],
    ) -> WorkspaceTaskOverlayStageView:
        state = WorkspaceTaskOverlayStageState(stage.state)
        if state == WorkspaceTaskOverlayStageState.ABANDONED:
            raise WorkspaceTaskStageConflict()
        return WorkspaceTaskOverlayStageView(
            stage_id=stage.id,
            task_id=stage.task_id,
            expected_overlay_version=stage.expected_overlay_version,
            state="sealed" if state == WorkspaceTaskOverlayStageState.SEALED else "staging",
            operations=[
                WorkspaceTaskOverlayStageOperationView(
                    client_operation_id=operation.client_operation_id,
                    operation_id=operation.id,
                    content_required=(
                        operation.kind != WorkspaceChangeKind.DELETE and operation.blob_key is None
                    ),
                )
                for operation in operations
            ],
        )

    @staticmethod
    def _to_workspace_task_view(
        task: WorkspaceTask,
        snapshot: WorkspaceSnapshot | None = None,
    ) -> WorkspaceTaskView:
        return WorkspaceTaskView(
            task_id=task.id,
            workspace_id=task.workspace_id,
            workspace_binding_id=task.workspace_binding_id,
            thread_id=task.thread_id,
            workspace_binding_version=task.workspace_binding_version,
            base_snapshot_id=task.base_snapshot_id,
            workspace_revision=None if snapshot is None else snapshot.workspace_revision,
            manifest_digest=None if snapshot is None else snapshot.manifest_digest,
            overlay_version=task.overlay_version,
            last_activity_at=task.last_activity_at,
            expires_at=task.expires_at,
        )

    @staticmethod
    def _to_snapshot_entry_view(entry: WorkspaceSnapshotEntry) -> WorkspaceSnapshotEntryView:
        return WorkspaceSnapshotEntryView(
            entry_id=entry.id,
            relative_path=entry.relative_path,
            size_bytes=entry.size_bytes,
            sha256=entry.sha256,
        )

    async def _current_workspace_for_root(
        self,
        session: AsyncSession,
        canonical_root_key: str,
    ) -> UUID | None:
        workspace_id = await session.scalar(
            select(WorkspaceBinding.workspace_id)
            .where(
                WorkspaceBinding.canonical_root_key_private == canonical_root_key,
                WorkspaceBinding.status != WorkspaceBindingStatus.REVOKED,
            )
            .limit(1)
        )
        return workspace_id if isinstance(workspace_id, UUID) else None

    async def _content_upload_expectation(
        self,
        changeset_id: UUID,
        operation_id: UUID,
    ) -> tuple[str, int]:
        async with self._session_factory() as session:
            changeset = await session.scalar(
                select(WorkspaceChangeSet).where(WorkspaceChangeSet.id == changeset_id)
            )
            if changeset is None:
                raise WorkspaceChangeSetNotFound()
            change = await session.scalar(
                select(WorkspaceChange).where(
                    WorkspaceChange.id == operation_id,
                    WorkspaceChange.changeset_id == changeset.id,
                )
            )
            if change is None:
                raise WorkspaceChangeOperationNotFound()
            if (
                changeset.state != WorkspaceChangeSetState.STAGING
                or change.kind == WorkspaceChangeKind.DELETE
                or change.result_blob_key is not None
                or change.result_sha256 is None
                or change.result_size_bytes is None
            ):
                raise WorkspaceChangeContentInvalid()
            return change.result_sha256, change.result_size_bytes

    def _expire_changeset_if_due(self, changeset: WorkspaceChangeSet) -> bool:
        if (
            changeset.state in {WorkspaceChangeSetState.READY, WorkspaceChangeSetState.CONFLICTED}
            and changeset.expires_at is not None
            and changeset.expires_at <= self._now()
        ):
            changeset.state = WorkspaceChangeSetState.EXPIRED
            changeset.expires_at = None
            return True
        return False

    async def _mark_changeset_conflicted(self, changeset_id: UUID) -> None:
        async with self._session_factory() as session, session.begin():
            changeset = await session.scalar(
                select(WorkspaceChangeSet)
                .where(WorkspaceChangeSet.id == changeset_id)
                .with_for_update()
            )
            if changeset is not None and changeset.state == WorkspaceChangeSetState.STAGING:
                changeset.state = WorkspaceChangeSetState.CONFLICTED
                changeset.expires_at = self._now() + _CHANGESET_RETENTION

    async def _complete_changeset_if_uploaded(
        self,
        session: AsyncSession,
        changeset: WorkspaceChangeSet,
    ) -> tuple[WorkspaceChangeSetView, bool]:
        changes = await self._changes_for_set(session, changeset.id)
        content_operations = [
            change for change in changes if change.kind != WorkspaceChangeKind.DELETE
        ]
        if any(change.result_blob_key is None for change in content_operations):
            return self._to_changeset_view(changeset, changes), False

        binding = await session.scalar(
            select(WorkspaceBinding).where(WorkspaceBinding.id == changeset.workspace_binding_id)
        )
        snapshot = await session.scalar(
            select(WorkspaceSnapshot).where(WorkspaceSnapshot.id == changeset.snapshot_id)
        )
        conflicts = True
        if (
            binding is not None
            and snapshot is not None
            and binding.binding_version == changeset.workspace_binding_version
            and snapshot.workspace_binding_id == binding.id
        ):
            snapshot_files = await self._snapshot_files(session, snapshot.id)
            async with workspace_file_operation_lock(session, changeset.workspace_id):
                conflicts = bool(
                    await asyncio.to_thread(
                        revalidate_workspace_changes,
                        Path(binding.canonical_root_private),
                        self._change_specs(changes),
                        snapshot_files,
                    )
                )
        changeset.expires_at = self._now() + _CHANGESET_RETENTION
        changeset.state = (
            WorkspaceChangeSetState.CONFLICTED if conflicts else WorkspaceChangeSetState.READY
        )
        await session.flush()
        return self._to_changeset_view(changeset, changes), conflicts

    async def _changes_for_set(
        self,
        session: AsyncSession,
        changeset_id: UUID,
    ) -> tuple[WorkspaceChange, ...]:
        return tuple(
            (
                await session.scalars(
                    select(WorkspaceChange)
                    .where(WorkspaceChange.changeset_id == changeset_id)
                    .order_by(WorkspaceChange.ordinal)
                )
            ).all()
        )

    async def _snapshot_files(
        self,
        session: AsyncSession,
        snapshot_id: UUID,
    ) -> tuple[SnapshotFile, ...]:
        entries = await session.scalars(
            select(WorkspaceSnapshotEntry)
            .where(WorkspaceSnapshotEntry.snapshot_id == snapshot_id)
            .order_by(WorkspaceSnapshotEntry.ordinal)
        )
        return tuple(
            SnapshotFile(
                relative_path=entry.relative_path,
                casefolded_path_key=entry.casefolded_path_key,
                sha256=entry.sha256,
            )
            for entry in entries
        )

    @staticmethod
    def _request_change_spec(operation: WorkspaceChangeOperation) -> WorkspaceChangeSpec:
        result_sha256 = getattr(operation, "result_sha256", None)
        size_bytes = getattr(operation, "size_bytes", None)
        baseline_sha256 = getattr(operation, "baseline_sha256", None)
        return WorkspaceChangeSpec(
            kind=operation.kind,
            relative_path=operation.relative_path,
            baseline_sha256=baseline_sha256,
            result_sha256=result_sha256,
            size_bytes=size_bytes,
        )

    @staticmethod
    def _change_specs(changes: tuple[WorkspaceChange, ...]) -> tuple[WorkspaceChangeSpec, ...]:
        return tuple(
            WorkspaceChangeSpec(
                kind=change.kind,
                relative_path=change.relative_path,
                baseline_sha256=change.baseline_sha256,
                result_sha256=change.result_sha256,
                size_bytes=change.result_size_bytes,
            )
            for change in changes
        )

    @staticmethod
    def _to_changeset_view(
        changeset: WorkspaceChangeSet,
        changes: tuple[WorkspaceChange, ...],
    ) -> WorkspaceChangeSetView:
        return WorkspaceChangeSetView(
            changeset_id=changeset.id,
            lease_id=changeset.lease_id,
            snapshot_id=changeset.snapshot_id,
            sandbox_generation=changeset.sandbox_generation,
            state=changeset.state,
            expires_at=changeset.expires_at,
            operations=[
                WorkspaceChangeSetOperationView(
                    client_operation_id=change.client_operation_id,
                    operation_id=change.id,
                    content_required=(
                        change.kind != WorkspaceChangeKind.DELETE and change.result_blob_key is None
                    ),
                )
                for change in changes
            ],
        )

    async def _current_workspace_for_root_in_new_session(
        self,
        canonical_root_key: str,
    ) -> UUID | None:
        async with self._session_factory() as session:
            return await self._current_workspace_for_root(session, canonical_root_key)

    @staticmethod
    def _constraint_name(error: IntegrityError) -> str | None:
        diagnostics = getattr(error.orig, "diag", None)
        constraint_name = getattr(diagnostics, "constraint_name", None)
        return constraint_name if isinstance(constraint_name, str) else None

    @staticmethod
    def _to_view(
        workspace: Workspace,
        binding: WorkspaceBinding,
    ) -> WorkspaceView:
        return WorkspaceView(
            id=workspace.id,
            is_listed=workspace.is_listed if workspace.is_listed is not None else True,
            system_key=workspace.system_key,
            name=workspace.name,
            kind=workspace.kind,
            status=workspace.status,
            sort_order=workspace.sort_order,
            primary_workspace=WorkspaceBindingView(
                id=binding.id,
                kind=binding.kind,
                display_name=binding.display_name,
                display_path=f"…/{binding.display_name}",
                status=binding.status,
                binding_version=binding.binding_version,
                sync_policy_version=binding.sync_policy_version,
                last_validated_at=binding.last_validated_at,
            ),
            created_at=workspace.created_at,
            updated_at=workspace.updated_at,
        )
