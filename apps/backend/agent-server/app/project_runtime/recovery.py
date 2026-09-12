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
    {"creating", "running", "interrupted", "cleanup_required"}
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
        self, project_id: UUID, workspace_binding_version: int
    ) -> ProjectRuntimeInspection:
        leases = tuple(
            lease
            for lease in await self._api.list_unresolved_workspace_run_leases(
                project_id=project_id
            )
            if lease.workspace_binding_version == workspace_binding_version
        )
        if len(leases) > 1:
            raise ProjectRuntimeRecoveryError("PROJECT_RUNTIME_CONTRACT_VIOLATION")
        lease = leases[0] if leases else None
        record = await self._repository.get(project_id)
        return ProjectRuntimeInspection(
            reason=_classify(lease, record),
            lease=lease,
            record=record,
        )

    async def reconcile(self) -> None:
        leases = await self._api.list_unresolved_workspace_run_leases()
        lease_by_project: dict[UUID, UnresolvedWorkspaceLease] = {}
        for lease in leases:
            if lease.project_id in lease_by_project:
                raise ProjectRuntimeRecoveryError("PROJECT_RUNTIME_CONTRACT_VIOLATION")
            lease_by_project[lease.project_id] = lease

        for record in await self._repository.list_records():
            lease = lease_by_project.get(record.project_id)
            if not mapping_matches_unresolved_lease(lease, record):
                await self._reconcile_cleanup(record)
                continue
            assert lease is not None
            if record.state == "cleanup_required":
                await self._reconcile_cleanup(record)
                continue
            if record.state == "killed":
                continue
            if lease.changeset_id is not None or lease.state in {
                "staging",
                "applying",
                "recovery_required",
            }:
                await self._reconcile_cleanup(record)
                continue
            try:
                if lease.state == "active" and record.state == "running":
                    await self._api.interrupt_workspace_run_lease(lease.lease_id)
                    await self._repository.transition(record, state="interrupted")
                elif lease.state == "active" and record.state == "interrupted":
                    await self._api.interrupt_workspace_run_lease(lease.lease_id)
                elif lease.state == "interrupted" and record.state == "running":
                    await self._repository.transition(record, state="interrupted")
                elif lease.state not in {"active", "interrupted"}:
                    await self._reconcile_cleanup(record)
            except SandboxMappingConflict:
                # A concurrent exact owner won the CAS.  Reconciliation never
                # replaces it or infers that execution should resume.
                continue

    async def recover(self, project_id: UUID, workspace_binding_version: int) -> None:
        inspected = await self.inspect(project_id, workspace_binding_version)
        if inspected.reason != "SANDBOX_RECOVERY_REQUIRED":
            raise ProjectRuntimeRecoveryError(
                inspected.reason or "PROJECT_RUNTIME_RECOVERY_NOT_REQUIRED"
            )
        lease = inspected.lease
        record = inspected.record
        if lease is None or record is None or lease.snapshot_id is None:
            raise ProjectRuntimeRecoveryError("SANDBOX_SESSION_LOST")
        if record.state == "running":
            if lease.state == "active":
                await self._api.interrupt_workspace_run_lease(lease.lease_id)
            record = await self._repository.transition(record, state="interrupted")
        elif lease.state == "active":
            await self._api.interrupt_workspace_run_lease(lease.lease_id)
        if record.state != "interrupted" or not mapping_matches_unresolved_lease(lease, record):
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

    async def cleanup(self, project_id: UUID) -> None:
        record = await self._repository.get(project_id)
        if record is None or record.state == "killed":
            return
        if record.state not in _MUTABLE_MAPPING_STATES:
            raise ProjectRuntimeRecoveryError("SANDBOX_MAPPING_INVALID")
        if not self._cleanup_available:
            if record.state != "cleanup_required":
                await self._repository.transition(record, state="cleanup_required")
            raise ProjectRuntimeRecoveryError("E2B_CREDENTIAL_MISSING")
        await self._lifecycle.kill(record)

    async def abandon(self, project_id: UUID, workspace_binding_version: int) -> None:
        inspected = await self.inspect(project_id, workspace_binding_version)
        lease = inspected.lease
        if lease is None:
            return
        if lease.changeset_id is not None:
            raise ProjectRuntimeRecoveryError("WORKSPACE_CHANGESET_INVALID")
        record = inspected.record
        if record is not None and record.state in _MUTABLE_MAPPING_STATES:
            await self.cleanup(project_id)
        await self._api.abort_workspace_run_lease(lease.lease_id)

    async def _reconcile_cleanup(self, record: SandboxGenerationRecord) -> None:
        if record.state == "killed":
            return
        if not self._cleanup_available:
            if record.state != "cleanup_required":
                try:
                    await self._repository.transition(record, state="cleanup_required")
                except SandboxMappingConflict:
                    pass
            return
        try:
            await self._lifecycle.kill(record)
        except Exception:
            # The lifecycle first persists cleanup_required.  Provider failure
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
    if record is not None and record.state == "cleanup_required":
        return "SANDBOX_CLEANUP_REQUIRED"
    if lease is not None and (
        lease.state == "recovery_required"
        or lease.changeset_state == "recovery_required"
    ):
        return "WORKSPACE_APPLY_RECOVERY_REQUIRED"
    if lease is not None and lease.changeset_state == "conflicted":
        return "WORKSPACE_SYNC_CONFLICT"
    if lease is None:
        if record is not None and record.state in _MUTABLE_MAPPING_STATES:
            return "SANDBOX_CLEANUP_REQUIRED"
        return None
    if record is None or record.state == "killed":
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
    if lease.state == "interrupted" or record.state == "interrupted":
        return "SANDBOX_RECOVERY_REQUIRED"
    return "PROJECT_WORKSPACE_BUSY"
