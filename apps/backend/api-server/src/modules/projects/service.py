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

from sqlalchemy import Select, and_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.common.exceptions import (
    ProjectArchived,
    ProjectKindMismatch,
    ProjectNotFound,
    ProjectUnavailable,
    ProjectWorkspaceBusy,
    WorkspaceApplyRecoveryRequired,
    WorkspaceBindingChanged,
    WorkspaceChangeContentInvalid,
    WorkspaceChangeOperationNotFound,
    WorkspaceChangeSetInvalid,
    WorkspaceChangeSetNotFound,
    WorkspaceIntentConsumed,
    WorkspaceIntentExpired,
    WorkspaceRootAlreadyBound,
    WorkspaceRunLeaseNotFound,
    WorkspaceRunLeaseStale,
    WorkspaceRunLeaseStateMismatch,
    WorkspaceRunLeaseTerminal,
    WorkspaceSnapshotEntryNotFound,
    WorkspaceSnapshotNotFound,
    WorkspaceSyncConflict,
)
from src.modules.projects.enums import (
    ProjectKind,
    ProjectStatus,
    WorkspaceApplyJournalState,
    WorkspaceApplyJournalStepState,
    WorkspaceBindingStatus,
    WorkspaceChangeKind,
    WorkspaceChangeSetState,
    WorkspaceRunLeaseState,
    WorkspaceSnapshotState,
)
from src.modules.projects.models import (
    Project,
    WorkspaceApplyJournal,
    WorkspaceApplyJournalStep,
    WorkspaceBinding,
    WorkspaceChange,
    WorkspaceChangeSet,
    WorkspaceFolderIntent,
    WorkspaceRunLease,
    WorkspaceSnapshot,
    WorkspaceSnapshotEntry,
)
from src.modules.projects.schemas import (
    ProjectCreate,
    ProjectPatch,
    ProjectRelink,
    ProjectView,
    RuntimeBindingView,
    WorkspaceBindingView,
    WorkspaceFolderIntentSummary,
)
from src.modules.projects.sync_schemas import (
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
    WorkspaceUnresolvedLeaseView,
)
from src.modules.projects.workspace.apply_journal import (
    ApplyOperation,
    WorkspaceApplyError,
    WorkspaceApplyExecutor,
)
from src.modules.projects.workspace.blob_store import BlobStore, BlobStoreError
from src.modules.projects.workspace.changeset import (
    SnapshotFile,
    WorkspaceChangeSpec,
    revalidate_workspace_changes,
    validate_changeset_operations,
)
from src.modules.projects.workspace.changeset import (
    WorkspaceChangeSetInvalid as WorkspaceChangeSetMetadataInvalid,
)
from src.modules.projects.workspace.limits import WorkspaceLimits
from src.modules.projects.workspace.path_policy import WorkspacePathPolicy
from src.modules.projects.workspace.snapshot import (
    WorkspaceSnapshotCapture,
    WorkspaceSnapshotCapturer,
    WorkspaceSnapshotChanged,
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


_LEASE_HEARTBEAT_DEADLINE = timedelta(seconds=90)
_UNRESOLVED_LEASE_PAGE_SIZE = 64
_CHANGESET_RETENTION = timedelta(days=7)
_TERMINAL_LEASE_STATES = frozenset(
    {WorkspaceRunLeaseState.COMPLETED, WorkspaceRunLeaseState.ABORTED}
)


def is_workspace_intent_expired(expires_at: datetime, now: datetime) -> bool:
    return expires_at <= now


def _workspace_directory_is_available(path: Path) -> bool:
    try:
        return path.is_dir()
    except OSError:
        return False


class ProjectService:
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

    async def capture_workspace_snapshot(
        self,
        project_id: UUID,
        lease_id: UUID,
    ) -> WorkspaceSnapshot:
        snapshot_id: UUID | None = None
        captured: WorkspaceSnapshotCapture | None = None
        try:
            async with self._session_factory() as session, session.begin():
                project, binding = await self._get_project_and_binding(
                    session, project_id, for_update=True
                )
                lease = await session.scalar(
                    select(WorkspaceRunLease)
                    .where(WorkspaceRunLease.id == lease_id)
                    .with_for_update()
                )
                if lease is None or lease.project_id != project.id:
                    raise WorkspaceRunLeaseNotFound()
                if lease.snapshot_id is not None:
                    snapshot = await session.scalar(
                        select(WorkspaceSnapshot).where(WorkspaceSnapshot.id == lease.snapshot_id)
                    )
                    if snapshot is None or snapshot.state != WorkspaceSnapshotState.COMMITTED:
                        raise WorkspaceSnapshotNotFound()
                    return snapshot
                if not self._is_preparing_lease_for_binding(lease, project, binding):
                    raise WorkspaceSnapshotChanged()
                assert lease is not None
                snapshot_id = uuid4()
                captured = await asyncio.to_thread(
                    self._snapshot_capturer.capture,
                    Path(binding.canonical_root_private),
                    snapshot_id=snapshot_id,
                )
                snapshot = WorkspaceSnapshot(
                    id=snapshot_id,
                    project_id=project.id,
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
        except Exception:
            if captured is not None and snapshot_id is not None:
                self._snapshot_capturer.cleanup(snapshot_id)
            raise

    async def acquire_workspace_run_lease(
        self,
        project_id: UUID,
        request: WorkspaceRunLeaseAcquire,
    ) -> WorkspaceRunLeaseView:
        try:
            async with self._session_factory() as session, session.begin():
                project, binding = await self._get_project_and_binding(
                    session, project_id, for_update=True
                )
                await self._require_current_active_binding(
                    session, project, binding, request.workspace_binding_version
                )
                existing = await session.scalar(
                    select(WorkspaceRunLease).where(
                        WorkspaceRunLease.project_id == project.id,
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
                    project_id=project.id,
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
            winner = await self._get_idempotent_lease(project_id, request)
            if winner is None:
                raise ProjectWorkspaceBusy() from error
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
            project = await session.scalar(select(Project).where(Project.id == lease.project_id))
            if (
                project is None
                or project.status == ProjectStatus.ARCHIVED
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
            project_id = lease.project_id
        snapshot = await self.capture_workspace_snapshot(project_id, lease_id)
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
        project_id: UUID | None,
        thread_id: UUID | None,
    ) -> list[WorkspaceUnresolvedLeaseView]:
        async with self._session_factory() as session:
            statement = (
                select(WorkspaceRunLease)
                .where(WorkspaceRunLease.state.not_in(_TERMINAL_LEASE_STATES))
                .order_by(WorkspaceRunLease.created_at, WorkspaceRunLease.id)
                .limit(_UNRESOLVED_LEASE_PAGE_SIZE)
            )
            if project_id is not None:
                statement = statement.where(WorkspaceRunLease.project_id == project_id)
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
                project_id=lease.project_id,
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
        request_specs = tuple(
            self._request_change_spec(operation) for operation in request.operations
        )
        async with self._session_factory() as session, session.begin():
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
                or snapshot.workspace_revision != binding.workspace_revision
            ):
                raise WorkspaceBindingChanged()
            snapshot_files = await self._snapshot_files(session, snapshot.id)
            try:
                validate_changeset_operations(request_specs, snapshot_files)
            except WorkspaceChangeSetMetadataInvalid as error:
                raise WorkspaceChangeSetInvalid() from error

            changeset = WorkspaceChangeSet(
                id=uuid4(),
                project_id=lease.project_id,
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
                or binding.workspace_revision != snapshot.workspace_revision
            ):
                raise WorkspaceBindingChanged()
            snapshot_files = await self._snapshot_files(session, snapshot.id)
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
        for operation in operations:
            try:
                await asyncio.to_thread(
                    self._apply_executor.apply,
                    root,
                    changeset_id,
                    operation,
                )
            except WorkspaceApplyError as error:
                await self._mark_apply_recovery_required(changeset_id, str(error))
                raise WorkspaceApplyRecoveryRequired() from error
            async with self._session_factory() as session, session.begin():
                step = await session.scalar(
                    select(WorkspaceApplyJournalStep)
                    .join(
                        WorkspaceApplyJournal,
                        WorkspaceApplyJournal.id == WorkspaceApplyJournalStep.journal_id,
                    )
                    .where(
                        WorkspaceApplyJournal.changeset_id == changeset_id,
                        WorkspaceApplyJournalStep.ordinal == operation.ordinal,
                    )
                    .with_for_update()
                )
                if step is None:
                    raise WorkspaceApplyRecoveryRequired()
                step.state = WorkspaceApplyJournalStepState.APPLIED
                step.completed_at = self._now()

        async with self._session_factory() as session, session.begin():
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
            lease = await session.scalar(
                select(WorkspaceRunLease)
                .where(WorkspaceRunLease.id == changeset.lease_id)
                .with_for_update()
            )
            if committed_journal is None or lease is None:
                raise WorkspaceApplyRecoveryRequired()
            stored_steps = await session.scalars(
                select(WorkspaceApplyJournalStep).where(
                    WorkspaceApplyJournalStep.journal_id == committed_journal.id
                )
            )
            if any(step.state != WorkspaceApplyJournalStepState.APPLIED for step in stored_steps):
                raise WorkspaceApplyRecoveryRequired()
            binding = await self._lease_binding(session, lease)
            changes = await self._changes_for_set(session, changeset.id)
            committed_journal.state = WorkspaceApplyJournalState.COMMITTED
            committed_journal.committed_at = self._now()
            changeset.state = WorkspaceChangeSetState.APPLIED
            lease.state = WorkspaceRunLeaseState.COMPLETED
            if changes:
                binding.workspace_revision += 1
            await session.flush()
            result = self._to_changeset_view(changeset, changes)

        try:
            for operation in operations:
                await asyncio.to_thread(self._apply_executor.cleanup, root, changeset_id, operation)
        except WorkspaceApplyError as error:
            raise WorkspaceApplyRecoveryRequired() from error
        return result

    async def recover_workspace_changeset(self, changeset_id: UUID) -> WorkspaceChangeSetView:
        """Explicitly finish committed cleanup or roll an uncommitted journal back exactly."""
        root: Path | None = None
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
            operations = tuple(pending_operations)
            committed = journal.state == WorkspaceApplyJournalState.COMMITTED
            if committed:
                if changeset.state != WorkspaceChangeSetState.APPLIED:
                    raise WorkspaceApplyRecoveryRequired()
                response = self._to_changeset_view(changeset, changes)
            elif (
                changeset.state != WorkspaceChangeSetState.RECOVERY_REQUIRED
                or journal.state != WorkspaceApplyJournalState.RECOVERY_REQUIRED
                or lease.state != WorkspaceRunLeaseState.RECOVERY_REQUIRED
            ):
                raise WorkspaceApplyRecoveryRequired()

        assert root is not None
        if committed:
            try:
                for operation in operations:
                    await asyncio.to_thread(
                        self._apply_executor.cleanup, root, changeset_id, operation
                    )
            except WorkspaceApplyError as error:
                raise WorkspaceApplyRecoveryRequired() from error
            assert response is not None
            return response

        try:
            for operation in reversed(operations):
                await asyncio.to_thread(
                    self._apply_executor.rollback, root, changeset_id, operation
                )
        except WorkspaceApplyError as error:
            await self._mark_apply_recovery_required(changeset_id, str(error))
            raise WorkspaceApplyRecoveryRequired() from error

        async with self._session_factory() as session, session.begin():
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
            if (
                changeset.state != WorkspaceChangeSetState.RECOVERY_REQUIRED
                or journal.state != WorkspaceApplyJournalState.RECOVERY_REQUIRED
                or lease.state != WorkspaceRunLeaseState.RECOVERY_REQUIRED
            ):
                raise WorkspaceApplyRecoveryRequired()
            steps = await session.scalars(
                select(WorkspaceApplyJournalStep).where(
                    WorkspaceApplyJournalStep.journal_id == journal.id
                )
            )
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
            await session.flush()
            changes = await self._changes_for_set(session, changeset.id)
            return self._to_changeset_view(changeset, changes)

    async def abandon_workspace_changeset(self, changeset_id: UUID) -> WorkspaceChangeSetView:
        """Discard only private staged result blobs and release this exact Project lease."""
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

    async def create_managed(self, request: ProjectCreate) -> ProjectView:
        project_id = uuid4()
        binding_id = uuid4()
        root = self._path_policy.allocate_managed_root(self._data_dir, project_id)
        root.private_path.mkdir(parents=True, exist_ok=False)
        try:
            async with self._session_factory() as session, session.begin():
                project = Project(
                    id=project_id,
                    name=request.name or "",
                    kind=request.kind,
                    primary_workspace_binding_id=binding_id,
                )
                binding = WorkspaceBinding(
                    id=binding_id,
                    project_id=project_id,
                    kind=request.kind,
                    canonical_root_private=str(root.private_path),
                    canonical_root_key_private=root.private_key,
                    display_name=root.display_name,
                    binding_version=1,
                )
                session.add_all((project, binding))
                await session.flush()
                response = self._to_view(project, binding)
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

    async def create_linked(self, request: ProjectCreate) -> ProjectView:
        workspace_intent_id = request.workspace_intent_id
        if workspace_intent_id is None:
            raise ValueError("linked projects require a workspace intent")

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
                existing_project_id = await self._current_project_for_root(
                    session, canonical_root_key
                )
                if existing_project_id is not None:
                    raise WorkspaceRootAlreadyBound(existing_project_id)

                project = Project(
                    id=uuid4(),
                    name=request.name or intent.display_name,
                    kind=request.kind,
                    primary_workspace_binding_id=uuid4(),
                )
                binding = WorkspaceBinding(
                    id=project.primary_workspace_binding_id,
                    project_id=project.id,
                    kind=request.kind,
                    canonical_root_private=intent.canonical_root_private,
                    canonical_root_key_private=canonical_root_key,
                    display_name=intent.display_name,
                    binding_version=1,
                )
                intent.consumed_at = self._now()
                session.add_all((project, binding))
                await session.flush()
                return self._to_view(project, binding)
        except IntegrityError as error:
            if self._constraint_name(error) != "workspace_bindings_one_current_root_unique":
                raise
            if canonical_root_key is None:
                raise
            existing_project_id = await self._current_project_for_root_in_new_session(
                canonical_root_key
            )
            if existing_project_id is None:
                raise
            raise WorkspaceRootAlreadyBound(existing_project_id) from error

    async def relink(self, project_id: UUID, request: ProjectRelink) -> ProjectView:
        canonical_root_key: str | None = None
        try:
            async with self._session_factory() as session, session.begin():
                project = await session.scalar(
                    select(Project).where(Project.id == project_id).with_for_update()
                )
                if project is None:
                    raise ProjectNotFound()
                if project.status == ProjectStatus.ARCHIVED:
                    raise ProjectArchived(project.id)

                old_binding = await session.scalar(
                    select(WorkspaceBinding)
                    .where(
                        WorkspaceBinding.id == project.primary_workspace_binding_id,
                        WorkspaceBinding.project_id == project.id,
                    )
                    .with_for_update()
                )
                if old_binding is None:
                    raise ProjectNotFound()

                managed_recovery = (
                    project.kind == ProjectKind.MANAGED
                    and project.status == ProjectStatus.UNAVAILABLE
                    and old_binding.status
                    in {
                        WorkspaceBindingStatus.MISSING,
                        WorkspaceBindingStatus.UNAVAILABLE,
                        WorkspaceBindingStatus.CHANGED,
                    }
                )
                if project.kind != ProjectKind.LINKED and not managed_recovery:
                    raise ProjectKindMismatch(project.id)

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
                existing_project_id = await self._current_project_for_root(
                    session, canonical_root_key
                )
                if existing_project_id is not None:
                    raise WorkspaceRootAlreadyBound(existing_project_id)

                await self._invalidate_unresolved_leases(session, project.id)
                old_binding.status = WorkspaceBindingStatus.REVOKED
                await session.flush()
                binding = WorkspaceBinding(
                    id=uuid4(),
                    project_id=project.id,
                    kind=ProjectKind.LINKED,
                    canonical_root_private=intent.canonical_root_private,
                    canonical_root_key_private=canonical_root_key,
                    display_name=intent.display_name,
                    binding_version=old_binding.binding_version + 1,
                )
                if managed_recovery:
                    project.kind = ProjectKind.LINKED
                project.primary_workspace_binding_id = binding.id
                project.status = ProjectStatus.ACTIVE
                intent.consumed_at = self._now()
                session.add(binding)
                await session.flush()
                await session.refresh(project)
                return self._to_view(project, binding)
        except IntegrityError as error:
            if self._constraint_name(error) != "workspace_bindings_one_current_root_unique":
                raise
            if canonical_root_key is None:
                raise
            existing_project_id = await self._current_project_for_root_in_new_session(
                canonical_root_key
            )
            if existing_project_id is None:
                raise
            raise WorkspaceRootAlreadyBound(existing_project_id) from error

    async def list(self, include_archived: bool = False) -> list[ProjectView]:
        statement = self._project_binding_statement().order_by(
            Project.sort_order, Project.created_at
        )
        if not include_archived:
            statement = statement.where(Project.status != ProjectStatus.ARCHIVED)

        async with self._session_factory() as session:
            result = await session.execute(statement)
            return [self._to_view(project, binding) for project, binding in result.tuples()]

    async def get(self, project_id: UUID) -> ProjectView:
        return await self.refresh_availability(project_id)

    async def refresh_availability(self, project_id: UUID) -> ProjectView:
        """Refresh only the current root's directory metadata for a selected Project."""
        async with self._session_factory() as session:
            async with session.begin():
                project, binding = await self._get_project_and_binding(session, project_id)
                if project.status == ProjectStatus.ARCHIVED:
                    return self._to_view(project, binding)

                root_is_available = self._workspace_availability_probe(
                    Path(binding.canonical_root_private)
                )
                project.status = (
                    ProjectStatus.ACTIVE if root_is_available else ProjectStatus.UNAVAILABLE
                )
                binding.status = (
                    WorkspaceBindingStatus.ACTIVE
                    if root_is_available
                    else WorkspaceBindingStatus.MISSING
                )
                await session.flush()
                await session.refresh(project)
                response = self._to_view(project, binding)
            return response

    async def get_runtime_binding(
        self,
        project_id: UUID,
        binding_version: int,
    ) -> RuntimeBindingView:
        async with self._session_factory() as session, session.begin():
            project, binding = await self._get_project_and_binding(session, project_id)
            if project.status == ProjectStatus.ARCHIVED:
                raise ProjectArchived(project.id)

            root_is_available = self._workspace_availability_probe(
                Path(binding.canonical_root_private)
            )
            project.status = (
                ProjectStatus.ACTIVE if root_is_available else ProjectStatus.UNAVAILABLE
            )
            binding.status = (
                WorkspaceBindingStatus.ACTIVE
                if root_is_available
                else WorkspaceBindingStatus.MISSING
            )
            await session.flush()
            await session.refresh(project)
            current_version = binding.binding_version
            current_status = project.status
            current_binding_status = binding.status
            sync_policy_version = binding.sync_policy_version

        if binding_version != current_version:
            raise WorkspaceBindingChanged()
        if (
            current_status != ProjectStatus.ACTIVE
            or current_binding_status != WorkspaceBindingStatus.ACTIVE
        ):
            raise ProjectUnavailable(project_id)
        return RuntimeBindingView(
            project_id=project_id,
            workspace_binding_version=current_version,
            project_status=ProjectStatus.ACTIVE,
            binding_availability="available",
            sync_policy_version=sync_policy_version,
        )

    @staticmethod
    def _is_preparing_lease_for_binding(
        lease: WorkspaceRunLease | None,
        project: Project,
        binding: WorkspaceBinding,
    ) -> bool:
        return (
            lease is not None
            and lease.project_id == project.id
            and lease.workspace_binding_id == binding.id
            and lease.workspace_binding_version == binding.binding_version
            and lease.state == WorkspaceRunLeaseState.PREPARING
            and lease.snapshot_id is None
        )

    async def patch(self, project_id: UUID, request: ProjectPatch) -> ProjectView:
        async with self._session_factory() as session, session.begin():
            project, binding = await self._get_project_and_binding(session, project_id)
            if project.status == ProjectStatus.ARCHIVED:
                if request.archive is True:
                    return self._to_view(project, binding)
                raise ProjectArchived(project.id)

            if request.archive is True:
                await self._invalidate_unresolved_leases(session, project.id)
                project.status = ProjectStatus.ARCHIVED
            if request.name is not None:
                project.name = request.name
            if request.sort_order is not None:
                project.sort_order = request.sort_order

            await session.flush()
            await session.refresh(project)
            return self._to_view(project, binding)

    @staticmethod
    def _project_binding_statement() -> Select[tuple[Project, WorkspaceBinding]]:
        return select(Project, WorkspaceBinding).join(
            WorkspaceBinding,
            and_(
                WorkspaceBinding.id == Project.primary_workspace_binding_id,
                WorkspaceBinding.project_id == Project.id,
            ),
        )

    async def _get_project_and_binding(
        self,
        session: AsyncSession,
        project_id: UUID,
        *,
        for_update: bool = False,
    ) -> tuple[Project, WorkspaceBinding]:
        statement = self._project_binding_statement().where(Project.id == project_id)
        if for_update:
            statement = statement.with_for_update()
        result = await session.execute(statement)
        row = result.tuples().one_or_none()
        if row is None:
            raise ProjectNotFound()
        return row[0], row[1]

    async def _require_current_active_binding(
        self,
        session: AsyncSession,
        project: Project,
        binding: WorkspaceBinding,
        requested_binding_version: int,
    ) -> None:
        if project.status == ProjectStatus.ARCHIVED:
            raise ProjectArchived(project.id)
        if requested_binding_version != binding.binding_version:
            raise WorkspaceBindingChanged()

        root_is_available = self._workspace_availability_probe(Path(binding.canonical_root_private))
        project.status = ProjectStatus.ACTIVE if root_is_available else ProjectStatus.UNAVAILABLE
        binding.status = (
            WorkspaceBindingStatus.ACTIVE if root_is_available else WorkspaceBindingStatus.MISSING
        )
        await session.flush()
        if not root_is_available:
            raise ProjectUnavailable(project.id)

    async def _get_idempotent_lease(
        self,
        project_id: UUID,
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
                    WorkspaceRunLease.project_id == project_id,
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
        project_id: UUID,
    ) -> None:
        leases = list(
            (
                await session.scalars(
                    select(WorkspaceRunLease)
                    .where(
                        WorkspaceRunLease.project_id == project_id,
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
            project_id=lease.project_id,
            thread_id=lease.thread_id,
            run_id=lease.run_id,
            workspace_binding_version=lease.workspace_binding_version,
            workspace_revision=binding.workspace_revision,
            sync_policy_version=binding.sync_policy_version,
            state=lease.state,
            heartbeat_deadline=lease.heartbeat_deadline,
        )

    @staticmethod
    def _to_snapshot_view(snapshot: WorkspaceSnapshot) -> WorkspaceSnapshotView:
        return WorkspaceSnapshotView(
            snapshot_id=snapshot.id,
            project_id=snapshot.project_id,
            workspace_binding_version=snapshot.workspace_binding_version,
            workspace_revision=snapshot.workspace_revision,
            sync_policy_version=snapshot.sync_policy_version,
            state=snapshot.state,
            manifest_digest=snapshot.manifest_digest,
        )

    @staticmethod
    def _to_snapshot_entry_view(entry: WorkspaceSnapshotEntry) -> WorkspaceSnapshotEntryView:
        return WorkspaceSnapshotEntryView(
            entry_id=entry.id,
            relative_path=entry.relative_path,
            size_bytes=entry.size_bytes,
            sha256=entry.sha256,
        )

    async def _current_project_for_root(
        self,
        session: AsyncSession,
        canonical_root_key: str,
    ) -> UUID | None:
        project_id = await session.scalar(
            select(WorkspaceBinding.project_id)
            .where(
                WorkspaceBinding.canonical_root_key_private == canonical_root_key,
                WorkspaceBinding.status != WorkspaceBindingStatus.REVOKED,
            )
            .limit(1)
        )
        return project_id if isinstance(project_id, UUID) else None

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

    async def _mark_apply_recovery_required(self, changeset_id: UUID, reason: str) -> None:
        async with self._session_factory() as session, session.begin():
            changeset = await session.scalar(
                select(WorkspaceChangeSet)
                .where(WorkspaceChangeSet.id == changeset_id)
                .with_for_update()
            )
            if changeset is None:
                return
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
            changeset.state = WorkspaceChangeSetState.RECOVERY_REQUIRED
            if lease is not None:
                lease.state = WorkspaceRunLeaseState.RECOVERY_REQUIRED
            if journal is not None:
                journal.state = WorkspaceApplyJournalState.RECOVERY_REQUIRED
                journal.recovery_reason = reason[:100]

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
            and binding.workspace_revision == snapshot.workspace_revision
            and snapshot.workspace_binding_id == binding.id
        ):
            snapshot_files = await self._snapshot_files(session, snapshot.id)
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

    async def _current_project_for_root_in_new_session(
        self,
        canonical_root_key: str,
    ) -> UUID | None:
        async with self._session_factory() as session:
            return await self._current_project_for_root(session, canonical_root_key)

    @staticmethod
    def _constraint_name(error: IntegrityError) -> str | None:
        diagnostics = getattr(error.orig, "diag", None)
        constraint_name = getattr(diagnostics, "constraint_name", None)
        return constraint_name if isinstance(constraint_name, str) else None

    @staticmethod
    def _to_view(
        project: Project,
        binding: WorkspaceBinding,
    ) -> ProjectView:
        return ProjectView(
            id=project.id,
            system_key=project.system_key,
            name=project.name,
            kind=project.kind,
            status=project.status,
            sort_order=project.sort_order,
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
            created_at=project.created_at,
            updated_at=project.updated_at,
        )
