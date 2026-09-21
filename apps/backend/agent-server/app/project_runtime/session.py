from __future__ import annotations

import asyncio
from dataclasses import dataclass
from types import TracebackType
from typing import Any, Literal, Protocol
from uuid import UUID, uuid4

from app.project_runtime.sandbox.e2b import E2B_TIMEOUT_SECONDS
from app.project_runtime.sandbox.lifecycle import ManagedProjectSandbox
from app.project_runtime.workspace.manifest import WorkspaceManifestOperation
from app.project_runtime.workspace.sync import (
    CollectedWorkspaceResult,
    SnapshotEntry,
    SnapshotPage,
)

_HEARTBEAT_INTERVAL_SECONDS = 15.0


class ProjectExecutionSessionError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category


@dataclass(frozen=True, slots=True)
class WorkspaceLease:
    lease_id: UUID
    project_id: UUID
    thread_id: UUID
    workspace_binding_version: int
    state: str


@dataclass(frozen=True, slots=True)
class WorkspaceSnapshot:
    snapshot_id: UUID


@dataclass(frozen=True, slots=True)
class WorkspaceStageOperation:
    client_operation_id: UUID
    kind: Literal["add", "modify", "delete"]
    relative_path: str
    baseline_sha256: str | None
    result_sha256: str | None
    size_bytes: int | None


class WorkspaceExecutionApi(Protocol):
    async def acquire_workspace_run_lease(self, **kwargs: Any) -> WorkspaceLease: ...

    async def capture_workspace_snapshot(self, lease_id: UUID) -> WorkspaceSnapshot: ...

    async def list_snapshot_entries(
        self, snapshot_id: UUID, cursor: int | None
    ) -> SnapshotPage: ...

    async def heartbeat_workspace_run_lease(
        self, lease_id: UUID, **kwargs: Any
    ) -> None: ...

    async def complete_workspace_run_lease(self, lease_id: UUID) -> None: ...

    async def interrupt_workspace_run_lease(self, lease_id: UUID) -> None: ...

    async def abort_workspace_run_lease(self, lease_id: UUID) -> None: ...

    async def stage_workspace_changeset(
        self, lease_id: UUID, **kwargs: Any
    ) -> tuple[UUID, dict[UUID, UUID]]: ...

    async def upload_workspace_changeset_content(
        self, changeset_id: UUID, operation_id: UUID, content: bytes
    ) -> None: ...

    async def apply_workspace_changeset(self, changeset_id: UUID) -> None: ...


class WorkspaceSessionSynchronizer(Protocol):
    async def seed(self, **kwargs: Any) -> Any: ...

    async def collect_result(self, **kwargs: Any) -> CollectedWorkspaceResult: ...


class ProjectExecutionSession:
    """One Project run's lease, offline generation, heartbeat and terminal owner."""

    def __init__(
        self,
        *,
        api: WorkspaceExecutionApi,
        lifecycle: Any,
        synchronizer: WorkspaceSessionSynchronizer,
        lease: WorkspaceLease,
        snapshot: WorkspaceSnapshot,
        managed: Any,
        baseline_entries: tuple[SnapshotEntry, ...],
        heartbeat_interval_seconds: float = _HEARTBEAT_INTERVAL_SECONDS,
    ) -> None:
        self._api = api
        self._lifecycle = lifecycle
        self._synchronizer = synchronizer
        self.lease = lease
        self.snapshot = snapshot
        self.managed = managed
        self._baseline_entries = baseline_entries
        self._heartbeat_interval_seconds = heartbeat_interval_seconds
        self._heartbeat_task: asyncio.Task[None] | None = None
        self._heartbeat_error: BaseException | None = None
        self._heartbeat_failed = asyncio.Event()
        self._terminal = False
        self._closed = False

    @classmethod
    async def open(
        cls,
        *,
        api: WorkspaceExecutionApi,
        lifecycle: Any,
        synchronizer: WorkspaceSessionSynchronizer,
        project_id: UUID,
        thread_id: UUID,
        run_id: UUID,
        workspace_binding_version: int,
        network_mode: Literal["offline", "online"],
        permission_profile_revision: int,
        heartbeat_interval_seconds: float = _HEARTBEAT_INTERVAL_SECONDS,
    ) -> ProjectExecutionSession:
        lease: WorkspaceLease | None = None
        managed: Any | None = None
        may_abort_open_failure = False
        try:
            lease = await api.acquire_workspace_run_lease(
                project_id=project_id,
                thread_id=thread_id,
                run_id=run_id,
                workspace_binding_version=workspace_binding_version,
            )
            if lease.state != "preparing":
                category = (
                    "SANDBOX_RECOVERY_REQUIRED"
                    if lease.state == "interrupted"
                    else "PROJECT_WORKSPACE_BUSY"
                )
                raise ProjectExecutionSessionError(category)
            may_abort_open_failure = True
            snapshot = await api.capture_workspace_snapshot(lease.lease_id)
            baseline_entries = await _read_all_snapshot_entries(api, snapshot.snapshot_id)

            # Thread-scoped sandbox reuse: connect to running sandbox if same thread and matching security posture
            repository = getattr(lifecycle, "_repository", None)
            if repository is not None:
                try:
                    existing_record = await repository.get(project_id)
                    if (
                        existing_record is not None
                        and existing_record.state == "running"
                        and (existing_record.thread_id == thread_id or existing_record.thread_id is None)
                        and existing_record.workspace_binding_version == workspace_binding_version
                        and existing_record.network_mode == network_mode
                        and existing_record.permission_profile_revision == permission_profile_revision
                    ):
                        connected = await lifecycle.connect(
                            existing_record,
                            expected_network_mode=network_mode,
                            expected_profile_revision=permission_profile_revision,
                        )
                        rebind_fn = getattr(repository, "rebind_run", None)
                        if callable(rebind_fn):
                            updated_record = await rebind_fn(existing_record, lease_id=lease.lease_id)
                            managed = ManagedProjectSandbox(
                                record=updated_record,
                                sandbox=connected.sandbox,
                                backend=connected.backend,
                            )
                        else:
                            managed = connected
                        if hasattr(managed.sandbox, "set_timeout"):
                            await managed.sandbox.set_timeout(E2B_TIMEOUT_SECONDS)
                except Exception:
                    managed = None

            if managed is None:
                managed = await lifecycle.create(
                    project_id=project_id,
                    workspace_binding_version=workspace_binding_version,
                    lease_id=lease.lease_id,
                    thread_id=thread_id,
                    network_mode=network_mode,
                    permission_profile_revision=permission_profile_revision,
                )
                await synchronizer.seed(
                    snapshot_id=snapshot.snapshot_id,
                    sandbox=managed.sandbox,
                    backend=managed.backend,
                )

            await api.heartbeat_workspace_run_lease(
                lease.lease_id,
                state="active",
                sandbox_generation=managed.record.generation,
            )
        except BaseException as error:
            if lease is not None and may_abort_open_failure:
                await _abort_open_failure(api, lifecycle, lease, managed)
            if isinstance(error, ProjectExecutionSessionError):
                raise
            raise ProjectExecutionSessionError(_safe_category(error)) from error
        return cls(
            api=api,
            lifecycle=lifecycle,
            synchronizer=synchronizer,
            lease=lease,
            snapshot=snapshot,
            managed=managed,
            baseline_entries=baseline_entries,
            heartbeat_interval_seconds=heartbeat_interval_seconds,
        )

    @classmethod
    async def reconnect(
        cls,
        *,
        api: WorkspaceExecutionApi,
        lifecycle: Any,
        synchronizer: WorkspaceSessionSynchronizer,
        lease: WorkspaceLease,
        snapshot: WorkspaceSnapshot,
        record: Any,
        workspace_binding_version: int,
        expected_network_mode: Literal["offline", "online"],
        expected_profile_revision: int,
        heartbeat_interval_seconds: float = _HEARTBEAT_INTERVAL_SECONDS,
    ) -> ProjectExecutionSession:
        if (
            record.project_id != lease.project_id
            or record.thread_id != lease.thread_id
            or record.lease_id != lease.lease_id
            or record.workspace_binding_version != workspace_binding_version
            or record.state != "interrupted"
            or record.network_mode != expected_network_mode
            or record.permission_profile_revision != expected_profile_revision
        ):
            raise ProjectExecutionSessionError("WORKSPACE_BINDING_CHANGED")
        try:
            managed = await lifecycle.connect(
                record,
                expected_network_mode=expected_network_mode,
                expected_profile_revision=expected_profile_revision,
            )
            await api.heartbeat_workspace_run_lease(
                lease.lease_id,
                state="active",
                sandbox_generation=record.generation,
            )
            baseline_entries = await _read_all_snapshot_entries(api, snapshot.snapshot_id)
        except BaseException as error:
            if isinstance(error, ProjectExecutionSessionError):
                raise
            raise ProjectExecutionSessionError("SANDBOX_SESSION_LOST") from error
        return cls(
            api=api,
            lifecycle=lifecycle,
            synchronizer=synchronizer,
            lease=lease,
            snapshot=snapshot,
            managed=managed,
            baseline_entries=baseline_entries,
            heartbeat_interval_seconds=heartbeat_interval_seconds,
        )

    async def __aenter__(self) -> ProjectExecutionSession:
        self._heartbeat_task = asyncio.create_task(self._heartbeat_loop())
        return self

    async def __aexit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        del exception_type, traceback
        if self._closed:
            return False
        self._closed = True
        await self._stop_heartbeat()
        if self._terminal:
            return False
        if exception is None:
            await self._interrupt()
            return False
        await self._abort_and_kill()
        return False

    async def finish(
        self, *, has_mutations: bool = True, keep_alive: bool = False
    ) -> None:
        if self._heartbeat_error is not None:
            raise ProjectExecutionSessionError("API_SERVER_UNAVAILABLE") from self._heartbeat_error
        if self._closed or self._terminal:
            raise ProjectExecutionSessionError("PROJECT_RUNTIME_SESSION_CLOSED")
        await self._stop_heartbeat()
        if self._heartbeat_error is not None:
            raise ProjectExecutionSessionError("API_SERVER_UNAVAILABLE") from self._heartbeat_error
        try:
            if not has_mutations:
                # 零副作用快速直通：跳过耗时数秒的远程 Manifest 扫描与文件哈希比对
                await self._api.complete_workspace_run_lease(self.lease.lease_id)
                self._terminal = True
                if not keep_alive:
                    await self._kill_after_terminal()
                return

            result = await self._synchronizer.collect_result(
                snapshot_id=self.snapshot.snapshot_id,
                baseline_entries=self._baseline_entries,
                sandbox=self.managed.sandbox,
                backend=self.managed.backend,
            )
            if not result.operations:
                await self._api.complete_workspace_run_lease(self.lease.lease_id)
                self._terminal = True
                if not keep_alive:
                    await self._kill_after_terminal()
                return
            await self._stage_upload_apply(result)
            self._terminal = True
            if not keep_alive:
                await self._kill_after_terminal()
        except ProjectExecutionSessionError as error:
            if error.category == "WORKSPACE_SYNC_CONFLICT":
                self._terminal = True
                await self._kill_after_terminal()
                raise
            await self._abort_and_kill()
            raise
        except BaseException as error:
            category = _safe_category(error)
            if category == "WORKSPACE_SYNC_CONFLICT":
                # A conflict is an intentional durable recovery state.  Its
                # lease must remain unresolved so the authenticated UI can
                # export or explicitly abandon the exact staged result.
                self._terminal = True
                await self._kill_after_terminal()
                raise ProjectExecutionSessionError(category) from error
            await self._abort_and_kill()
            raise ProjectExecutionSessionError(category) from error

    async def wait_for_heartbeat_failure(self, *, timeout_seconds: float) -> None:
        try:
            await asyncio.wait_for(self._heartbeat_failed.wait(), timeout_seconds)
        except TimeoutError as error:
            raise ProjectExecutionSessionError("PROJECT_RUNTIME_SESSION_HEALTHY") from error

    async def _stage_upload_apply(self, result: CollectedWorkspaceResult) -> None:
        operations = tuple(_to_stage_operation(operation) for operation in result.operations)
        changeset_id, operation_ids = await self._api.stage_workspace_changeset(
            self.lease.lease_id,
            snapshot_id=self.snapshot.snapshot_id,
            sandbox_generation=self.managed.record.generation,
            operations=operations,
        )
        for operation in operations:
            if operation.kind == "delete":
                continue
            operation_id = operation_ids.get(operation.client_operation_id)
            content = result.content_by_path.get(operation.relative_path)
            if operation_id is None or content is None:
                raise ProjectExecutionSessionError("WORKSPACE_SYNC_INVALID")
            await self._api.upload_workspace_changeset_content(
                changeset_id, operation_id, content
            )
        await self._api.apply_workspace_changeset(changeset_id)

    async def _heartbeat_loop(self) -> None:
        try:
            while True:
                await asyncio.sleep(self._heartbeat_interval_seconds)
                await self._api.heartbeat_workspace_run_lease(
                    self.lease.lease_id,
                    state="active",
                    sandbox_generation=self.managed.record.generation,
                )
        except asyncio.CancelledError:
            raise
        except BaseException as error:
            self._heartbeat_error = error
            self._heartbeat_failed.set()
            try:
                await self._abort_and_kill()
            except ProjectExecutionSessionError as cleanup_error:
                self._heartbeat_error = cleanup_error

    async def _stop_heartbeat(self) -> None:
        if self._heartbeat_task is None:
            return
        self._heartbeat_task.cancel()
        try:
            await self._heartbeat_task
        except asyncio.CancelledError:
            pass
        self._heartbeat_task = None

    async def _interrupt(self) -> None:
        if self.managed.record.network_mode == "online":
            await self._abort_and_kill()
            return
        try:
            await self._api.interrupt_workspace_run_lease(self.lease.lease_id)
            await self._lifecycle.mark_interrupted(self.managed.record)
        except BaseException as error:
            raise ProjectExecutionSessionError(_safe_category(error)) from error
        self._terminal = True

    async def _abort_and_kill(self) -> None:
        try:
            await self._api.abort_workspace_run_lease(self.lease.lease_id)
        except BaseException:
            pass
        self._terminal = True
        await self._kill_after_terminal()

    async def _kill_after_terminal(self) -> None:
        try:
            await self._lifecycle.kill(self.managed.record)
        except BaseException as error:
            raise ProjectExecutionSessionError("SANDBOX_CLEANUP_REQUIRED") from error


async def _read_all_snapshot_entries(
    api: WorkspaceExecutionApi, snapshot_id: UUID
) -> tuple[SnapshotEntry, ...]:
    cursor: int | None = None
    entries: list[SnapshotEntry] = []
    seen: set[int] = set()
    while True:
        page = await api.list_snapshot_entries(snapshot_id, cursor)
        entries.extend(page.entries)
        if page.next_cursor is None:
            return tuple(entries)
        if page.next_cursor in seen:
            raise ProjectExecutionSessionError("WORKSPACE_SYNC_INVALID")
        seen.add(page.next_cursor)
        cursor = page.next_cursor


async def _abort_open_failure(
    api: WorkspaceExecutionApi,
    lifecycle: Any,
    lease: WorkspaceLease,
    managed: Any | None,
) -> None:
    try:
        await api.abort_workspace_run_lease(lease.lease_id)
    except BaseException:
        pass
    if managed is not None:
        try:
            await lifecycle.kill(managed.record)
        except BaseException:
            return


def _to_stage_operation(operation: WorkspaceManifestOperation) -> WorkspaceStageOperation:
    return WorkspaceStageOperation(
        client_operation_id=uuid4(),
        kind=operation.kind,
        relative_path=operation.relative_path,
        baseline_sha256=operation.baseline_sha256,
        result_sha256=operation.result_sha256,
        size_bytes=operation.result_size_bytes,
    )


def _safe_category(error: BaseException) -> str:
    category = getattr(error, "category", None)
    if category in {
        "E2B_CREDENTIAL_MISSING",
        "E2B_UNAVAILABLE",
        "WORKSPACE_SYNC_CONFLICT",
        "WORKSPACE_APPLY_RECOVERY_REQUIRED",
        "WORKSPACE_BINDING_CHANGED",
        "PROJECT_WORKSPACE_BUSY",
        "SANDBOX_CLEANUP_REQUIRED",
        "SANDBOX_SESSION_LOST",
    }:
        return category
    return "PROJECT_RUNTIME_UNAVAILABLE"
