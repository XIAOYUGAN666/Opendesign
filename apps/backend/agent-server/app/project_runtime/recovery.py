from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from app.project_runtime.api_server_client import UnresolvedWorkspaceLease
from app.project_runtime.sandbox.repository import (
    SandboxGenerationRecord,
    SandboxMappingConflict,
    SandboxStoreRepository,
)
from app.project_runtime.session import (
    ProjectExecutionSession,
    WorkspaceLease,
    WorkspaceSnapshot,
)

SessionReconnect = Callable[..., Awaitable[ProjectExecutionSession]]
_MUTABLE_MAPPING_STATES = frozenset(
    {"creating", "active", "idle", "disposing", "quarantined"}
)


class ProjectRuntimeRecoveryError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category


@dataclass(frozen=True, slots=True)
class ProjectRuntimeInspection:
    reason: str | None
    lease: UnresolvedWorkspaceLease | None
    record: SandboxGenerationRecord | None


class ProjectRuntimeRecoveryService:
    """Classify and explicitly recover durable Project execution state."""

    def __init__(
        self,
        *,
        api: Any,
        repository: SandboxStoreRepository,
        lifecycle: Any,
        synchronizer: Any,
        cleanup_available: bool,
        reconnect_session: SessionReconnect | None = None,
    ) -> None:
        self._api = api
        self._repository = repository
        self._lifecycle = lifecycle
        self._synchronizer = synchronizer
        self._cleanup_available = cleanup_available
        self._reconnect_session = reconnect_session or ProjectExecutionSession.reconnect

    async def inspect(
        self,
        project_id: UUID,
        workspace_binding_version: int,
        thread_id: UUID | None = None,
    ) -> ProjectRuntimeInspection:
        leases = tuple(
            lease
            for lease in await self._api.list_unresolved_workspace_run_leases(
                project_id=project_id, thread_id=thread_id
            )
            if lease.workspace_binding_version == workspace_binding_version
            and (thread_id is None or lease.thread_id == thread_id)
        )
        if len(leases) > 1:
            return ProjectRuntimeInspection(
                reason="PROJECT_WORKSPACE_BUSY", lease=None, record=None
            )
        lease = leases[0] if leases else None
        selected_thread = (
            thread_id
            if thread_id is not None
            else (None if lease is None else lease.thread_id)
        )
        record = (
            None
            if selected_thread is None
            else await self._repository.get(project_id, selected_thread)
        )
        return ProjectRuntimeInspection(
            reason=_classify(lease, record),
            lease=lease,
            record=record,
        )

    async def reconcile(self) -> None:
        leases = await self._api.list_unresolved_workspace_run_leases()
        lease_by_thread: dict[tuple[UUID, UUID], UnresolvedWorkspaceLease] = {}
        for lease in leases:
            key = (lease.project_id, lease.thread_id)
            if key in lease_by_thread:
                raise ProjectRuntimeRecoveryError("PROJECT_RUNTIME_CONTRACT_VIOLATION")
            lease_by_thread[key] = lease

        for record in await self._repository.list_records():
            lease = lease_by_thread.get((record.project_id, record.thread_id))
            if record.state == "idle" and record.lease_id is None and lease is None:
                continue
            if not mapping_matches_unresolved_lease(lease, record):
                await self._reconcile_cleanup(record)
                continue
            assert lease is not None
            if record.state in {"disposing", "quarantined"}:
                await self._reconcile_cleanup(record)
                continue
            if record.state == "disposed":
                continue
            if lease.changeset_id is not None or lease.state in {
                "staging",
                "applying",
                "recovery_required",
            }:
                await self._reconcile_cleanup(record)
                continue
            try:
                if lease.state == "active" and record.state == "active":
                    await self._api.interrupt_workspace_run_lease(lease.lease_id)
                    await self._repository.mark_idle(record, keep_lease=True)
                elif lease.state == "active" and record.state == "idle":
                    await self._api.interrupt_workspace_run_lease(lease.lease_id)
                elif lease.state == "interrupted" and record.state == "active":
                    await self._repository.mark_idle(record, keep_lease=True)
                elif lease.state not in {"active", "interrupted"}:
                    await self._reconcile_cleanup(record)
            except SandboxMappingConflict:
                # A concurrent exact owner won the CAS.  Reconciliation never
                # replaces it or infers that execution should resume.
                continue

    async def recover(
        self,
        project_id: UUID,
        workspace_binding_version: int,
        thread_id: UUID | None = None,
    ) -> None:
        inspected = await self.inspect(project_id, workspace_binding_version, thread_id)
        if inspected.reason != "SANDBOX_RECOVERY_REQUIRED":
            raise ProjectRuntimeRecoveryError(
                inspected.reason or "PROJECT_RUNTIME_RECOVERY_NOT_REQUIRED"
            )
        lease = inspected.lease
        record = inspected.record
        if lease is None or record is None or lease.snapshot_id is None:
            raise ProjectRuntimeRecoveryError("SANDBOX_SESSION_LOST")
        if record.state == "active":
            if lease.state == "active":
                await self._api.interrupt_workspace_run_lease(lease.lease_id)
            record = await self._repository.mark_idle(record, keep_lease=True)
        elif lease.state == "active":
            await self._api.interrupt_workspace_run_lease(lease.lease_id)
        if record.state != "idle" or not mapping_matches_unresolved_lease(
            lease, record
        ):
            raise ProjectRuntimeRecoveryError("SANDBOX_SESSION_LOST")

        session = await self._reconnect_session(
            api=self._api,
            lifecycle=self._lifecycle,
            synchronizer=self._synchronizer,
            lease=WorkspaceLease(
                lease_id=lease.lease_id,
                project_id=lease.project_id,
                thread_id=lease.thread_id,
                workspace_binding_version=lease.workspace_binding_version,
                state="interrupted",
            ),
            snapshot=WorkspaceSnapshot(snapshot_id=lease.snapshot_id),
            record=record,
            workspace_binding_version=workspace_binding_version,
            expected_network_mode=record.network_mode,
            expected_profile_revision=record.permission_profile_revision,
        )
        async with session:
            await session.finish()

    async def cleanup(self, project_id: UUID, thread_id: UUID | None = None) -> None:
        records = await self._repository.list_records()
        matching = tuple(
            record
            for record in records
            if record.project_id == project_id
            and (thread_id is None or record.thread_id == thread_id)
        )
        if not matching:
            return
        if len(matching) != 1:
            raise ProjectRuntimeRecoveryError("PROJECT_RUNTIME_CONTRACT_VIOLATION")
        record = matching[0]
        if record.state == "disposed":
            return
        if record.state not in _MUTABLE_MAPPING_STATES:
            raise ProjectRuntimeRecoveryError("SANDBOX_MAPPING_INVALID")
        if not self._cleanup_available:
            if record.state != "disposing":
                await self._repository.mark_cleanup_required(record)
            raise ProjectRuntimeRecoveryError("E2B_CREDENTIAL_MISSING")
        await self._lifecycle.kill(record)

    async def abandon(
        self,
        project_id: UUID,
        workspace_binding_version: int,
        thread_id: UUID | None = None,
    ) -> None:
        inspected = await self.inspect(project_id, workspace_binding_version, thread_id)
        lease = inspected.lease
        if lease is None:
            return
        if lease.changeset_id is not None:
            raise ProjectRuntimeRecoveryError("WORKSPACE_CHANGESET_INVALID")
        record = inspected.record
        if record is not None and record.state in _MUTABLE_MAPPING_STATES:
            await self.cleanup(project_id, record.thread_id)
        await self._api.abort_workspace_run_lease(lease.lease_id)

    async def _reconcile_cleanup(self, record: SandboxGenerationRecord) -> None:
        if record.state == "disposed":
            return
        if not self._cleanup_available:
            if record.state != "disposing":
                try:
                    await self._repository.mark_cleanup_required(record)
                except SandboxMappingConflict:
                    pass
            return
        try:
            await self._lifecycle.kill(record)
        except Exception:
            # The lifecycle first persists disposing. Provider failure
            # is therefore a safely classified state for a later explicit retry.
            return


def mapping_matches_unresolved_lease(
    lease: UnresolvedWorkspaceLease | None,
    record: SandboxGenerationRecord,
) -> bool:
    return bool(
        lease is not None
        and record.project_id == lease.project_id
        and record.workspace_binding_version == lease.workspace_binding_version
        and record.lease_id == lease.lease_id
        and record.thread_id == lease.thread_id
        and lease.sandbox_generation is not None
        and record.generation == lease.sandbox_generation
    )


def _classify(
    lease: UnresolvedWorkspaceLease | None,
    record: SandboxGenerationRecord | None,
) -> str | None:
    if lease is not None and (
        lease.state == "recovery_required"
        or lease.changeset_state == "recovery_required"
    ):
        return "WORKSPACE_APPLY_RECOVERY_REQUIRED"
    if lease is not None and lease.changeset_state == "conflicted":
        return "WORKSPACE_SYNC_CONFLICT"
    if record is not None and record.state in {"disposing", "quarantined"}:
        return "SANDBOX_CLEANUP_REQUIRED"
    if lease is None:
        if record is not None and record.state in _MUTABLE_MAPPING_STATES:
            return "SANDBOX_CLEANUP_REQUIRED"
        return None
    if record is None or record.state == "disposed":
        return (
            "SANDBOX_SESSION_LOST"
            if lease.state == "interrupted"
            else "PROJECT_WORKSPACE_BUSY"
        )
    if not mapping_matches_unresolved_lease(lease, record):
        return (
            "SANDBOX_CLEANUP_REQUIRED"
            if record.state in _MUTABLE_MAPPING_STATES
            else "SANDBOX_SESSION_LOST"
        )
    if lease.state == "interrupted" or record.state == "idle":
        return "SANDBOX_RECOVERY_REQUIRED"
    return "PROJECT_WORKSPACE_BUSY"
