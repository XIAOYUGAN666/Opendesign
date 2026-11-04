from __future__ import annotations

import asyncio
from dataclasses import dataclass, replace
from types import TracebackType
from typing import Any, Literal, Protocol
from uuid import UUID, uuid4

from app.workspace_runtime.sandbox.e2b import E2B_TIMEOUT_SECONDS
from app.workspace_runtime.sandbox.lifecycle import ManagedWorkspaceSandbox
from app.workspace_runtime.timing import RuntimeTiming
from app.workspace_runtime.filesystem.manifest import WorkspaceManifestOperation
from app.workspace_runtime.filesystem.sync import (
    CollectedWorkspaceResult,
    SnapshotEntry,
    SnapshotPage,
    WorkspaceTaskPage,
)
from app.workspace_runtime.workspace_draft import DraftReference

_HEARTBEAT_INTERVAL_SECONDS = 15.0


class WorkspaceExecutionSessionError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category


@dataclass(frozen=True, slots=True)
class WorkspaceLease:
    lease_id: UUID
    workspace_id: UUID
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

    async def open_workspace_task(self, **kwargs: Any) -> Any: ...

    async def refresh_workspace_task(self, task_id: UUID, **kwargs: Any) -> Any: ...

    async def list_workspace_task_entries(
        self, task_id: UUID, cursor: int | None
    ) -> WorkspaceTaskPage: ...

    async def read_workspace_task_entry(
        self, task_id: UUID, entry_id: UUID
    ) -> bytes: ...

    async def stage_workspace_task_overlay(
        self,
        task_id: UUID,
        *,
        lease_id: UUID,
        expected_overlay_version: int,
        logical_run_id: UUID,
        interrupt_id: str | None,
        operations: tuple[WorkspaceStageOperation, ...],
    ) -> Any: ...

    async def upload_workspace_task_overlay_content(
        self, task_id: UUID, stage_id: UUID, operation_id: UUID, content: bytes
    ) -> None: ...

    async def seal_workspace_task_overlay(self, task_id: UUID, stage_id: UUID) -> Any: ...

    async def commit_workspace_task(self, task_id: UUID, **kwargs: Any) -> str | None: ...

    async def get_workspace_task_draft(self, reference: DraftReference) -> None: ...

    async def abandon_workspace_task_draft(self, reference: DraftReference) -> bool: ...


class WorkspaceSessionSynchronizer(Protocol):
    async def seed(self, **kwargs: Any) -> Any: ...

    async def collect_result(self, **kwargs: Any) -> CollectedWorkspaceResult: ...


class WorkspaceExecutionSession:
    """One Workspace run's lease, offline generation, heartbeat and terminal owner."""

    @classmethod
    async def abandon_pending_draft(cls, pending) -> bool:
        """Settle only the frozen Thread's draft/environment through their owners."""
        import os

        from langgraph_sdk import get_client

        from app.workspace_runtime.api_server_client import ApiServerWorkspaceClient
        from app.workspace_runtime.environment import load_workspace_control_environment
        from app.workspace_runtime.sandbox.lifecycle import WorkspaceSandboxLifecycle
        from app.workspace_runtime.sandbox.repository import (
            PublicSandboxStoreAdapter,
            SandboxStoreRepository,
        )

        effective = pending.effective_run_context
        environment = load_workspace_control_environment(os.environ)
        api = ApiServerWorkspaceClient(environment)
        async with get_client(
            url=environment.agent_server_url,
            api_key=None,
            timeout=9.0,
            headers={
                "authorization": "Bearer "
                + environment.agent_server_runtime_token.get_secret_value()
            },
        ) as client:
            repository = SandboxStoreRepository(PublicSandboxStoreAdapter(client.store))
            record = await repository.get(effective.workspace_id, pending.thread_id)
            leases = await api.list_unresolved_workspace_run_leases(
                workspace_id=effective.workspace_id, thread_id=pending.thread_id
            )
            if any(
                lease.state != "interrupted" or lease.changeset_state is not None
                for lease in leases
            ):
                return False
            if record is not None and record.state != "disposed":
                if (
                    effective.sandbox_generation is None
                    or effective.workspace_run_lease_id is None
                    or record.workspace_binding_version
                    != effective.workspace_binding_version
                    or record.network_mode != effective.sandbox_network_mode
                    or record.permission_profile_revision
                    != effective.permission_profile_revision
                    or (
                        effective.sandbox_generation is not None
                        and record.generation != effective.sandbox_generation
                    )
                    or (
                        effective.workspace_run_lease_id is not None
                        and record.lease_id != effective.workspace_run_lease_id
                    )
                ):
                    return False
                lifecycle = WorkspaceSandboxLifecycle(
                    repository=repository,
                    has_e2b_credential=bool(os.environ.get("E2B_API_KEY", "").strip()),
                )
                if not await lifecycle.verify_provider_identity(record):
                    return False
                disposed = await lifecycle.kill(record)
                if disposed.state != "disposed":
                    return False
            elif record is None and effective.sandbox_generation is not None:
                return False
        if pending.workspace_draft is not None:
            return await api.abandon_workspace_task_draft(pending.workspace_draft)
        if effective.workspace_task_id is None:
            return True
        if effective.workspace_run_lease_id is None:
            return False
        # A task can have an interrupted read/no-change run without a draft.
        # Settle only that frozen lease; absence of a draft says nothing about
        # earlier cumulative task overlays, stages or bytes.
        if effective.sandbox_generation is not None and (
            record is None
            or record.generation != effective.sandbox_generation
            or record.workspace_binding_version != effective.workspace_binding_version
            or record.permission_profile_revision
            != effective.permission_profile_revision
            or record.network_mode != effective.sandbox_network_mode
        ):
            return False

        def matches(lease):
            return (
                lease.lease_id == effective.workspace_run_lease_id
                and lease.workspace_id == effective.workspace_id
                and lease.thread_id == pending.thread_id == effective.thread_id
                and lease.run_id == effective.logical_run_id
                and lease.workspace_binding_version
                == effective.workspace_binding_version
                and lease.sandbox_generation == effective.sandbox_generation
            )

        lease = await api.get_workspace_run_lease(effective.workspace_run_lease_id)
        if not matches(lease) or lease.state not in {"interrupted", "aborted"}:
            return False
        if lease.state == "interrupted":
            await api.abort_workspace_run_lease(lease.lease_id)
            lease = await api.get_workspace_run_lease(lease.lease_id)
        return matches(lease) and lease.state == "aborted"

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
        task: Any | None = None,
        logical_run_id: UUID | None = None,
        draft_reference: DraftReference | None = None,
        timing: RuntimeTiming | None = None,
        heartbeat_interval_seconds: float = _HEARTBEAT_INTERVAL_SECONDS,
    ) -> None:
        self._api = api
        self._lifecycle = lifecycle
        self._synchronizer = synchronizer
        self.lease = lease
        self.snapshot = snapshot
        self.managed = managed
        self._baseline_entries = baseline_entries
        self.task = task
        self._logical_run_id = logical_run_id
        self._draft_reference = draft_reference
        self.timing = timing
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
        workspace_id: UUID,
        thread_id: UUID,
        run_id: UUID,
        workspace_binding_version: int,
        network_mode: Literal["offline", "online"],
        permission_profile_revision: int,
        timing: RuntimeTiming | None = None,
        heartbeat_interval_seconds: float = _HEARTBEAT_INTERVAL_SECONDS,
    ) -> WorkspaceExecutionSession:
        timing = timing or RuntimeTiming(run_id=run_id, thread_id=thread_id)
        _mark_timing(timing, "run_admitted")
        lease: WorkspaceLease | None = None
        managed: Any | None = None
        may_abort_open_failure = False
        try:
            lease = await api.acquire_workspace_run_lease(
                workspace_id=workspace_id,
                thread_id=thread_id,
                run_id=run_id,
                workspace_binding_version=workspace_binding_version,
            )
            if lease.state != "preparing":
                category = (
                    "SANDBOX_RECOVERY_REQUIRED"
                    if lease.state == "interrupted"
                    else "WORKSPACE_BUSY"
                )
                raise WorkspaceExecutionSessionError(category)
            may_abort_open_failure = True
            _mark_timing(timing, "api_snapshot_started")
            snapshot = await api.capture_workspace_snapshot(lease.lease_id)
            baseline_entries = await _read_all_snapshot_entries(api, snapshot.snapshot_id)
            _mark_timing(timing, "api_snapshot_finished")

            # Thread-scoped sandbox reuse: connect to running sandbox if same thread and matching security posture
            repository = getattr(lifecycle, "_repository", None)
            if repository is not None:
                try:
                    existing_record = await repository.get(workspace_id, thread_id)
                    if (
                        existing_record is not None
                        and existing_record.state in {"active", "idle"}
                        and existing_record.workspace_binding_version == workspace_binding_version
                        and existing_record.network_mode == network_mode
                        and existing_record.permission_profile_revision == permission_profile_revision
                    ):
                        _mark_timing(timing, "sandbox_connect_started")
                        connected = await lifecycle.connect(
                            existing_record,
                            expected_network_mode=network_mode,
                            expected_profile_revision=permission_profile_revision,
                        )
                        rebind_fn = getattr(repository, "rebind_run", None)
                        if callable(rebind_fn):
                            updated_record = await rebind_fn(existing_record, lease_id=lease.lease_id)
                            managed = ManagedWorkspaceSandbox(
                                record=updated_record,
                                sandbox=connected.sandbox,
                                backend=connected.backend,
                            )
                        else:
                            managed = connected
                        if hasattr(managed.sandbox, "set_timeout"):
                            await managed.sandbox.set_timeout(E2B_TIMEOUT_SECONDS)
                        _mark_timing(timing, "sandbox_connect_finished")
                except Exception:
                    managed = None

            if managed is None:
                _mark_timing(timing, "sandbox_create_started")
                managed = await lifecycle.create(
                    workspace_id=workspace_id,
                    workspace_binding_version=workspace_binding_version,
                    lease_id=lease.lease_id,
                    thread_id=thread_id,
                    network_mode=network_mode,
                    permission_profile_revision=permission_profile_revision,
                )
                _mark_timing(timing, "sandbox_create_finished")

            _mark_timing(timing, "workspace_seed_started")
            await synchronizer.seed(
                snapshot_id=snapshot.snapshot_id,
                sandbox=managed.sandbox,
                backend=managed.backend,
            )
            _mark_timing(timing, "workspace_seed_finished")

            await api.heartbeat_workspace_run_lease(
                lease.lease_id,
                state="active",
                sandbox_generation=managed.record.generation,
            )
        except BaseException as error:
            if lease is not None and may_abort_open_failure:
                await _abort_open_failure(api, lifecycle, lease, managed)
            if isinstance(error, WorkspaceExecutionSessionError):
                raise
            raise WorkspaceExecutionSessionError(_safe_category(error)) from error
        return cls(
            api=api,
            lifecycle=lifecycle,
            synchronizer=synchronizer,
            lease=lease,
            snapshot=snapshot,
            managed=managed,
            baseline_entries=baseline_entries,
            timing=timing,
            heartbeat_interval_seconds=heartbeat_interval_seconds,
        )

    @classmethod
    async def open_task(
        cls,
        *,
        api: WorkspaceExecutionApi,
        lifecycle: Any,
        synchronizer: WorkspaceSessionSynchronizer,
        workspace_id: UUID,
        thread_id: UUID,
        run_id: UUID,
        logical_run_id: UUID | None = None,
        draft_reference: DraftReference | None = None,
        workspace_binding_version: int,
        network_mode: Literal["offline", "online"],
        permission_profile_revision: int,
        timing: RuntimeTiming | None = None,
        heartbeat_interval_seconds: float = _HEARTBEAT_INTERVAL_SECONDS,
    ) -> WorkspaceExecutionSession:
        """Open a short run lease only when a Workspace workspace tool is used."""

        timing = timing or RuntimeTiming(run_id=run_id, thread_id=thread_id)
        _mark_timing(timing, "run_admitted")
        lease: WorkspaceLease | None = None
        managed: Any | None = None
        may_abort_open_failure = False
        try:
            task = await api.open_workspace_task(
                workspace_id=workspace_id,
                thread_id=thread_id,
                workspace_binding_version=workspace_binding_version,
            )
            if (
                task.workspace_id != workspace_id
                or task.thread_id != thread_id
                or task.workspace_binding_version != workspace_binding_version
            ):
                raise WorkspaceExecutionSessionError(
                    "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"
                )
            lease = await api.acquire_workspace_run_lease(
                workspace_id=workspace_id,
                thread_id=thread_id,
                run_id=run_id,
                workspace_binding_version=workspace_binding_version,
            )
            if lease.state != "preparing":
                category = (
                    "SANDBOX_RECOVERY_REQUIRED"
                    if lease.state == "interrupted"
                    else "WORKSPACE_BUSY"
                )
                raise WorkspaceExecutionSessionError(category)
            may_abort_open_failure = True
            _mark_timing(timing, "api_snapshot_started")
            task = await api.refresh_workspace_task(task.task_id, lease_id=lease.lease_id)
            if task.base_snapshot_id is None:
                raise WorkspaceExecutionSessionError(
                    "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"
                )
            baseline_entries = await _read_all_task_entries(api, task.task_id)
            _mark_timing(timing, "api_snapshot_finished")
            _mark_timing(timing, "sandbox_create_started")
            managed = await lifecycle.acquire(
                workspace_id=workspace_id,
                thread_id=thread_id,
                workspace_binding_version=workspace_binding_version,
                lease_id=lease.lease_id,
                network_mode=network_mode,
                permission_profile_revision=permission_profile_revision,
            )
            _mark_timing(timing, "sandbox_create_finished")
            _mark_timing(timing, "workspace_seed_started")
            await synchronizer.prepare_task(
                task_id=task.task_id,
                sandbox=managed.sandbox,
                backend=managed.backend,
                effective_entries=baseline_entries,
            )
            _mark_timing(timing, "workspace_seed_finished")
            await api.heartbeat_workspace_run_lease(
                lease.lease_id,
                state="active",
                sandbox_generation=managed.record.generation,
            )
        except BaseException as error:
            if lease is not None and may_abort_open_failure:
                await _abort_open_failure(api, lifecycle, lease, managed)
            if isinstance(error, WorkspaceExecutionSessionError):
                raise
            raise WorkspaceExecutionSessionError(_safe_category(error)) from error
        return cls(
            api=api,
            lifecycle=lifecycle,
            synchronizer=synchronizer,
            lease=lease,
            snapshot=WorkspaceSnapshot(snapshot_id=task.base_snapshot_id),
            managed=managed,
            baseline_entries=baseline_entries,
            task=task,
            logical_run_id=logical_run_id or run_id,
            draft_reference=draft_reference,
            timing=timing,
            heartbeat_interval_seconds=heartbeat_interval_seconds,
        )

    @classmethod
    async def commit_pending_draft(
        cls,
        *,
        api: WorkspaceExecutionApi,
        reference: DraftReference,
        workspace_id: UUID,
        thread_id: UUID,
        run_id: UUID,
        workspace_binding_version: int,
    ) -> None:
        """Apply a checkpointed draft after approval without creating an E2B instance."""

        lease: WorkspaceLease | None = None
        commit_started = False
        try:
            await api.get_workspace_task_draft(reference)
            task = await api.open_workspace_task(
                workspace_id=workspace_id,
                thread_id=thread_id,
                workspace_binding_version=workspace_binding_version,
            )
            if (
                task.task_id != reference.task_id
                or task.workspace_id != workspace_id
                or task.thread_id != thread_id
                or task.workspace_binding_version != workspace_binding_version
                or task.overlay_version != reference.overlay_version
            ):
                raise WorkspaceExecutionSessionError("WORKSPACE_TASK_OVERLAY_STAGE_NOT_FOUND")
            lease = await api.acquire_workspace_run_lease(
                workspace_id=workspace_id,
                thread_id=thread_id,
                run_id=run_id,
                workspace_binding_version=workspace_binding_version,
            )
            if lease.state == "completed":
                commit_started = True
                state = await api.commit_workspace_task(
                    task.task_id,
                    lease_id=lease.lease_id,
                    expected_overlay_version=reference.overlay_version,
                    draft_reference=reference,
                )
            elif lease.state in {"preparing", "active"}:
                task = await api.refresh_workspace_task(
                    task.task_id, lease_id=lease.lease_id
                )
                if task.overlay_version != reference.overlay_version:
                    raise WorkspaceExecutionSessionError(
                        "WORKSPACE_TASK_OVERLAY_STAGE_NOT_FOUND"
                    )
                await api.heartbeat_workspace_run_lease(
                    lease.lease_id,
                    state="active",
                    sandbox_generation=None,
                )
                commit_started = True
                state = await api.commit_workspace_task(
                    task.task_id,
                    lease_id=lease.lease_id,
                    expected_overlay_version=reference.overlay_version,
                    draft_reference=reference,
                )
            else:
                raise WorkspaceExecutionSessionError("WORKSPACE_BUSY")
            if state not in {"applied", "conflicted"}:
                raise WorkspaceExecutionSessionError("WORKSPACE_SYNC_INVALID")
        except BaseException as error:
            if lease is not None and not commit_started:
                try:
                    await api.interrupt_workspace_run_lease(lease.lease_id)
                except BaseException:
                    pass
            if isinstance(error, WorkspaceExecutionSessionError):
                raise
            raise WorkspaceExecutionSessionError(_safe_category(error)) from error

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
        timing: RuntimeTiming | None = None,
        heartbeat_interval_seconds: float = _HEARTBEAT_INTERVAL_SECONDS,
    ) -> WorkspaceExecutionSession:
        if (
            record.workspace_id != lease.workspace_id
            or record.thread_id != lease.thread_id
            or record.lease_id != lease.lease_id
            or record.workspace_binding_version != workspace_binding_version
            or record.state != "idle"
            or record.network_mode != expected_network_mode
            or record.permission_profile_revision != expected_profile_revision
        ):
            raise WorkspaceExecutionSessionError("WORKSPACE_BINDING_CHANGED")
        try:
            _mark_timing(timing, "sandbox_connect_started")
            managed = await lifecycle.connect(
                record,
                expected_network_mode=expected_network_mode,
                expected_profile_revision=expected_profile_revision,
            )
            _mark_timing(timing, "sandbox_connect_finished")
            await api.heartbeat_workspace_run_lease(
                lease.lease_id,
                state="active",
                sandbox_generation=record.generation,
            )
            baseline_entries = await _read_all_snapshot_entries(api, snapshot.snapshot_id)
            _mark_timing(timing, "workspace_seed_started")
            await synchronizer.seed(
                snapshot_id=snapshot.snapshot_id,
                sandbox=managed.sandbox,
                backend=managed.backend,
            )
            _mark_timing(timing, "workspace_seed_finished")
        except BaseException as error:
            if isinstance(error, WorkspaceExecutionSessionError):
                raise
            raise WorkspaceExecutionSessionError("SANDBOX_SESSION_LOST") from error
        return cls(
            api=api,
            lifecycle=lifecycle,
            synchronizer=synchronizer,
            lease=lease,
            snapshot=snapshot,
            managed=managed,
            baseline_entries=baseline_entries,
            timing=timing,
            heartbeat_interval_seconds=heartbeat_interval_seconds,
        )

    async def __aenter__(self) -> WorkspaceExecutionSession:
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
            raise WorkspaceExecutionSessionError("API_SERVER_UNAVAILABLE") from self._heartbeat_error
        if self._closed or self._terminal:
            raise WorkspaceExecutionSessionError("WORKSPACE_RUNTIME_SESSION_CLOSED")
        keep_alive = keep_alive and self.managed.record.network_mode == "offline"
        await self._stop_heartbeat()
        if self._heartbeat_error is not None:
            raise WorkspaceExecutionSessionError("API_SERVER_UNAVAILABLE") from self._heartbeat_error
        try:
            if not has_mutations and self._draft_reference is None:
                # 零副作用快速直通：跳过耗时数秒的远程 Manifest 扫描与文件哈希比对
                _mark_timing(self.timing, "run_terminal_started")
                await self._api.complete_workspace_run_lease(self.lease.lease_id)
                self._terminal = True
                _mark_timing(self.timing, "run_terminal_finished")
                if keep_alive:
                    await self._mark_sandbox_idle()
                else:
                    await self._kill_after_terminal()
                return

            _mark_timing(self.timing, "workspace_collect_started")
            result = await self._synchronizer.collect_result(
                snapshot_id=self.snapshot.snapshot_id,
                baseline_entries=self._baseline_entries,
                sandbox=self.managed.sandbox,
                backend=self.managed.backend,
            )
            _mark_timing(self.timing, "workspace_collect_finished")
            if not result.operations:
                _mark_timing(self.timing, "run_terminal_started")
                if self._draft_reference is not None and self.task is not None:
                    result_state = await self._api.commit_workspace_task(
                        self.task.task_id,
                        lease_id=self.lease.lease_id,
                        expected_overlay_version=self._draft_reference.overlay_version,
                        draft_reference=self._draft_reference,
                    )
                    if result_state == "conflicted":
                        self._terminal = True
                        if keep_alive:
                            await self._mark_sandbox_idle()
                        else:
                            await self._kill_after_terminal()
                        _mark_timing(self.timing, "run_terminal_finished")
                        return
                else:
                    await self._api.complete_workspace_run_lease(self.lease.lease_id)
                self._terminal = True
                self._draft_reference = None
                _mark_timing(self.timing, "run_terminal_finished")
                if keep_alive:
                    await self._mark_sandbox_idle()
                else:
                    await self._kill_after_terminal()
                return
            _mark_timing(self.timing, "run_terminal_started")
            if self.task is None:
                await self._stage_upload_apply(result)
            else:
                result_state = await self._stage_upload_commit_task(result)
                if result_state == "conflicted":
                    self._terminal = True
                    if keep_alive:
                        await self._mark_sandbox_idle()
                    else:
                        await self._kill_after_terminal()
                    _mark_timing(self.timing, "run_terminal_finished")
                    return
            self._terminal = True
            _mark_timing(self.timing, "run_terminal_finished")
            if keep_alive:
                await self._mark_sandbox_idle()
            else:
                await self._kill_after_terminal()
        except WorkspaceExecutionSessionError as error:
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
                raise WorkspaceExecutionSessionError(category) from error
            await self._abort_and_kill()
            raise WorkspaceExecutionSessionError(category) from error

    async def wait_for_heartbeat_failure(self, *, timeout_seconds: float) -> None:
        try:
            await asyncio.wait_for(self._heartbeat_failed.wait(), timeout_seconds)
        except TimeoutError as error:
            raise WorkspaceExecutionSessionError("WORKSPACE_RUNTIME_SESSION_HEALTHY") from error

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
                raise WorkspaceExecutionSessionError("WORKSPACE_SYNC_INVALID")
            await self._api.upload_workspace_changeset_content(
                changeset_id, operation_id, content
            )
        _mark_timing(self.timing, "workspace_apply_started")
        await self._api.apply_workspace_changeset(changeset_id)
        _mark_timing(self.timing, "workspace_apply_finished")

    async def _stage_upload_commit_task(
        self, result: CollectedWorkspaceResult
    ) -> str | None:
        if self.task is None:
            raise WorkspaceExecutionSessionError("WORKSPACE_SYNC_INVALID")
        task_id = self.task.task_id
        logical_run_id = self._logical_run_id
        if logical_run_id is None:
            raise WorkspaceExecutionSessionError("WORKSPACE_SYNC_INVALID")
        await self._stage_task_overlay(result, interrupt_id=None)
        assert self.task is not None
        sealed = self.task
        state = await self._api.commit_workspace_task(
            task_id,
            lease_id=self.lease.lease_id,
            expected_overlay_version=sealed.overlay_version,
        )
        self._draft_reference = None
        _mark_timing(self.timing, "workspace_apply_finished")
        return state

    async def _stage_task_overlay(
        self,
        result: CollectedWorkspaceResult,
        *,
        interrupt_id: str | None,
    ) -> DraftReference | None:
        if self.task is None or self._logical_run_id is None:
            raise WorkspaceExecutionSessionError("WORKSPACE_SYNC_INVALID")
        operations = tuple(_to_stage_operation(operation) for operation in result.operations)
        if not operations:
            return None
        task_id = self.task.task_id
        stage_id, operation_ids = await self._api.stage_workspace_task_overlay(
            task_id,
            lease_id=self.lease.lease_id,
            expected_overlay_version=self.task.overlay_version,
            logical_run_id=self._logical_run_id,
            interrupt_id=interrupt_id,
            operations=operations,
        )
        for operation in operations:
            if operation.kind == "delete":
                continue
            operation_info = operation_ids.get(operation.client_operation_id)
            content = result.content_by_path.get(operation.relative_path)
            if operation_info is None or content is None:
                raise WorkspaceExecutionSessionError("WORKSPACE_SYNC_INVALID")
            operation_id, content_required = operation_info
            if content_required:
                await self._api.upload_workspace_task_overlay_content(
                    task_id, stage_id, operation_id, content
                )
        self.task = await self._api.seal_workspace_task_overlay(task_id, stage_id)
        if interrupt_id is None:
            return None
        return DraftReference(
            task_id=task_id,
            overlay_version=self.task.overlay_version,
            logical_run_id=self._logical_run_id,
            interrupt_id=interrupt_id,
        )

    async def seal_pending_draft(self, interrupt_id: str) -> DraftReference | None:
        if self.task is None or self.managed is None or self._closed or self._terminal:
            raise WorkspaceExecutionSessionError("WORKSPACE_RUNTIME_SESSION_CLOSED")
        if self._heartbeat_error is not None:
            raise WorkspaceExecutionSessionError("API_SERVER_UNAVAILABLE") from self._heartbeat_error
        await self._stop_heartbeat()
        try:
            result = await self._synchronizer.collect_result(
                snapshot_id=self.snapshot.snapshot_id,
                baseline_entries=self._baseline_entries,
                sandbox=self.managed.sandbox,
                backend=self.managed.backend,
            )
            reference = await self._stage_task_overlay(
                result, interrupt_id=interrupt_id
            )
            if reference is None and self._draft_reference is not None:
                if (
                    self._draft_reference.task_id == self.task.task_id
                    and self._draft_reference.logical_run_id == self._logical_run_id
                    and self._draft_reference.overlay_version == self.task.overlay_version
                ):
                    reference = self._draft_reference
            await self._api.interrupt_workspace_run_lease(self.lease.lease_id)
            if self.managed.record.network_mode == "online":
                await self._lifecycle.kill(self.managed.record)
            else:
                await self._lifecycle.mark_interrupted(self.managed.record)
            self._terminal = True
            self._draft_reference = reference
            return reference
        except BaseException as error:
            await self._abort_and_kill()
            if isinstance(error, WorkspaceExecutionSessionError):
                raise
            raise WorkspaceExecutionSessionError(_safe_category(error)) from error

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
            except WorkspaceExecutionSessionError as cleanup_error:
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
            raise WorkspaceExecutionSessionError(_safe_category(error)) from error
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
            _mark_timing(self.timing, "sandbox_kill_started")
            await self._lifecycle.kill(self.managed.record)
            _mark_timing(self.timing, "sandbox_kill_finished")
        except BaseException as error:
            raise WorkspaceExecutionSessionError("SANDBOX_CLEANUP_REQUIRED") from error

    async def _mark_sandbox_idle(self) -> None:
        mark_idle = getattr(self._lifecycle, "mark_idle", None)
        if not callable(mark_idle):
            return
        try:
            self.managed = replace(
                self.managed, record=await mark_idle(self.managed.record)
            )
        except Exception:
            # The API and checkpoint terminal boundary is already durable. A
            # later owner reconciliation can classify this still-active mapping.
            return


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
            raise WorkspaceExecutionSessionError("WORKSPACE_SYNC_INVALID")
        seen.add(page.next_cursor)
        cursor = page.next_cursor


async def _read_all_task_entries(
    api: WorkspaceExecutionApi, task_id: UUID
) -> tuple[SnapshotEntry, ...]:
    cursor: int | None = None
    entries: list[SnapshotEntry] = []
    overlay_version: int | None = None
    seen: set[int] = set()
    while True:
        page = await api.list_workspace_task_entries(task_id, cursor)
        if (
            page.task_id != task_id
            or (overlay_version is not None and page.overlay_version != overlay_version)
        ):
            raise WorkspaceExecutionSessionError("WORKSPACE_SYNC_INVALID")
        overlay_version = page.overlay_version
        entries.extend(page.entries)
        if page.next_cursor is None:
            return tuple(entries)
        if page.next_cursor in seen:
            raise WorkspaceExecutionSessionError("WORKSPACE_SYNC_INVALID")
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
        "WORKSPACE_BUSY",
        "SANDBOX_CLEANUP_REQUIRED",
        "SANDBOX_SESSION_LOST",
        "SANDBOX_TEMPLATE_UNAVAILABLE",
    }:
        return category
    return "WORKSPACE_RUNTIME_UNAVAILABLE"


def _mark_timing(timing: RuntimeTiming | None, phase: str) -> None:
    if timing is None:
        return
    try:
        timing.mark(phase)
    except Exception:
        # Timing is diagnostic only and must not affect the execution result.
        return
