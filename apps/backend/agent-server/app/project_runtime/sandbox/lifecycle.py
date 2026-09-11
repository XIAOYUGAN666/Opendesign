from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from uuid import UUID

from e2b import AsyncSandbox, SandboxNotFoundException
from langchain_e2b import AsyncE2BSandbox

from app.permission_profile.types import PermissionProfile
from app.project_runtime.sandbox.discovery import (
    SandboxDiscovery,
    SandboxDiscoveryError,
    creation_metadata,
)
from app.project_runtime.sandbox.e2b import (
    E2B_TIMEOUT_SECONDS,
    create_execution_backend,
)
from app.project_runtime.sandbox.repository import (
    SandboxGenerationRecord,
    SandboxMappingConflict,
    SandboxNetworkMode,
    SandboxRepositoryError,
    SandboxStoreRepository,
)

SandboxCreate = Callable[..., Awaitable[AsyncSandbox]]
SandboxConnect = Callable[..., Awaitable[AsyncSandbox]]


def network_mode_for_profile(profile: PermissionProfile) -> SandboxNetworkMode:
    return "online" if profile == "full_access" else "offline"


class ProjectSandboxLifecycleError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category


@dataclass(frozen=True, slots=True)
class ManagedProjectSandbox:
    record: SandboxGenerationRecord
    sandbox: AsyncSandbox
    backend: AsyncE2BSandbox


class ProjectSandboxLifecycle:
    """Own one exact E2B generation whose network posture was frozen at create."""

    def __init__(
        self,
        *,
        repository: SandboxStoreRepository,
        has_e2b_credential: bool,
        create_sandbox: SandboxCreate | None = None,
        connect_sandbox: SandboxConnect | None = None,
        discovery: SandboxDiscovery | None = None,
    ) -> None:
        self._repository = repository
        self._has_e2b_credential = has_e2b_credential
        self._create_sandbox = create_sandbox or AsyncSandbox.create
        self._connect_sandbox = connect_sandbox or AsyncSandbox.connect
        self._discovery = discovery or SandboxDiscovery()

    async def create(
        self,
        *,
        project_id: UUID,
        workspace_binding_version: int,
        lease_id: UUID,
        thread_id: UUID,
        network_mode: SandboxNetworkMode,
        permission_profile_revision: int,
    ) -> ManagedProjectSandbox:
        self._require_credential()
        expected = await self._repository.get(project_id)
        reservation = await self._repository.reserve_generation(
            project_id=project_id,
            workspace_binding_version=workspace_binding_version,
            lease_id=lease_id,
            thread_id=thread_id,
            network_mode=network_mode,
            permission_profile_revision=permission_profile_revision,
            expected=expected,
        )
        remote: AsyncSandbox | None = None
        try:
            remote = await self._create_sandbox(
                secure=True,
                allow_internet_access=network_mode == "online",
                timeout=E2B_TIMEOUT_SECONDS,
                metadata=creation_metadata(reservation.creation_correlation_id),
            )
            if not await remote.is_running():
                raise ProjectSandboxLifecycleError("E2B_UNAVAILABLE")
            sandbox_id = getattr(remote, "sandbox_id", None)
            if not isinstance(sandbox_id, str) or not sandbox_id:
                raise ProjectSandboxLifecycleError("E2B_UNAVAILABLE")
            record = await self._repository.activate_generation(
                reservation, sandbox_id=sandbox_id
            )
        except asyncio.CancelledError:
            await self._resolve_failed_create(reservation, remote)
            raise
        except SandboxRepositoryError as error:
            await self._resolve_failed_create(reservation, remote)
            raise ProjectSandboxLifecycleError("SANDBOX_CLEANUP_REQUIRED") from error
        except Exception as error:
            await self._resolve_failed_create(reservation, remote)
            if isinstance(error, ProjectSandboxLifecycleError):
                raise
            raise ProjectSandboxLifecycleError("E2B_UNAVAILABLE") from error
        return ManagedProjectSandbox(
            record=record,
            sandbox=remote,
            backend=create_execution_backend(remote),
        )

    async def connect(
        self,
        record: SandboxGenerationRecord,
        *,
        expected_network_mode: SandboxNetworkMode,
        expected_profile_revision: int,
    ) -> ManagedProjectSandbox:
        if (
            record.network_mode != expected_network_mode
            or record.permission_profile_revision != expected_profile_revision
            or record.sandbox_id is None
        ):
            raise ProjectSandboxLifecycleError("SANDBOX_SESSION_LOST")
        current = await self._repository.get(record.project_id)
        if current != record or record.state not in {"running", "interrupted"}:
            raise ProjectSandboxLifecycleError("SANDBOX_SESSION_LOST")
        try:
            remote = await self._connect_sandbox(record.sandbox_id.get_secret_value())
            running = await remote.is_running()
        except SandboxNotFoundException as error:
            raise ProjectSandboxLifecycleError("SANDBOX_SESSION_LOST") from error
        except Exception as error:
            raise ProjectSandboxLifecycleError("E2B_UNAVAILABLE") from error
        if not running:
            raise ProjectSandboxLifecycleError("SANDBOX_SESSION_LOST")
        return ManagedProjectSandbox(
            record=record,
            sandbox=remote,
            backend=create_execution_backend(remote),
        )

    async def reconcile_unknown_create(
        self, record: SandboxGenerationRecord
    ) -> SandboxGenerationRecord:
        if record.state not in {"creating", "recovery_required"}:
            raise ProjectSandboxLifecycleError("SANDBOX_SESSION_LOST")
        try:
            sandbox_id = await self._discovery.find_unique(record.creation_correlation_id)
        except SandboxDiscoveryError as error:
            await self._mark_recovery(record)
            raise ProjectSandboxLifecycleError("SANDBOX_CLEANUP_REQUIRED") from error
        if sandbox_id is None:
            try:
                return await self._repository.mark_killed(record)
            except SandboxMappingConflict as error:
                raise ProjectSandboxLifecycleError("SANDBOX_SESSION_LOST") from error
        try:
            remote = await self._connect_sandbox(sandbox_id)
            if not await remote.is_running():
                return await self._repository.mark_killed(record)
            return await self._repository.activate_generation(record, sandbox_id=sandbox_id)
        except SandboxMappingConflict as error:
            raise ProjectSandboxLifecycleError("SANDBOX_SESSION_LOST") from error
        except Exception as error:
            await self._mark_recovery(record)
            raise ProjectSandboxLifecycleError("SANDBOX_CLEANUP_REQUIRED") from error

    async def mark_interrupted(
        self, record: SandboxGenerationRecord
    ) -> SandboxGenerationRecord:
        if record.network_mode != "offline":
            raise ProjectSandboxLifecycleError("SANDBOX_SESSION_LOST")
        try:
            return await self._repository.transition(record, state="interrupted")
        except SandboxMappingConflict as error:
            raise ProjectSandboxLifecycleError("SANDBOX_SESSION_LOST") from error

    async def kill(self, record: SandboxGenerationRecord) -> SandboxGenerationRecord:
        """Kill-confirm only one mapped generation and preserve ambiguity for recovery."""

        if record.sandbox_id is None:
            await self._mark_recovery(record)
            raise ProjectSandboxLifecycleError("SANDBOX_CLEANUP_REQUIRED")
        try:
            cleanup_required = await self._repository.mark_cleanup_required(record)
        except SandboxMappingConflict as error:
            raise ProjectSandboxLifecycleError("SANDBOX_SESSION_LOST") from error
        try:
            self._require_credential()
            remote = await self._connect_sandbox(record.sandbox_id.get_secret_value())
            if await remote.is_running():
                await remote.kill()
            if await remote.is_running():
                raise ProjectSandboxLifecycleError("SANDBOX_CLEANUP_REQUIRED")
        except SandboxNotFoundException:
            pass
        except Exception as error:
            if isinstance(error, ProjectSandboxLifecycleError):
                raise
            raise ProjectSandboxLifecycleError("SANDBOX_CLEANUP_REQUIRED") from error
        try:
            return await self._repository.mark_killed(cleanup_required)
        except SandboxMappingConflict as error:
            raise ProjectSandboxLifecycleError("SANDBOX_SESSION_LOST") from error

    async def invalidate_and_kill(
        self,
        record: SandboxGenerationRecord,
        *,
        workspace_binding_version: int,
    ) -> SandboxGenerationRecord:
        if record.workspace_binding_version == workspace_binding_version:
            raise ProjectSandboxLifecycleError("WORKSPACE_BINDING_CHANGED")
        return await self.kill(record)

    async def _resolve_failed_create(
        self, reservation: SandboxGenerationRecord, remote: AsyncSandbox | None
    ) -> None:
        if remote is None:
            await self._mark_recovery(reservation)
            return
        try:
            if await remote.is_running():
                await remote.kill()
            if not await remote.is_running():
                await self._repository.mark_killed(reservation)
                return
        except Exception:
            pass
        await self._mark_recovery(reservation)

    async def _mark_recovery(self, record: SandboxGenerationRecord) -> None:
        try:
            await self._repository.mark_recovery_required(record)
        except (SandboxMappingConflict, SandboxRepositoryError):
            return

    def _require_credential(self) -> None:
        if not self._has_e2b_credential:
            raise ProjectSandboxLifecycleError("E2B_CREDENTIAL_MISSING")
