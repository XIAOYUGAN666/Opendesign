from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from uuid import UUID

from e2b import AsyncSandbox
from langchain_e2b import AsyncE2BSandbox

from app.project_runtime.sandbox.e2b import (
    E2B_TIMEOUT_SECONDS,
    create_execution_backend,
)
from app.project_runtime.sandbox.repository import (
    SandboxGenerationRecord,
    SandboxMappingConflict,
    SandboxRepositoryError,
    SandboxStoreRepository,
)

SandboxCreate = Callable[..., Awaitable[AsyncSandbox]]
SandboxConnect = Callable[..., Awaitable[AsyncSandbox]]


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
    """Own an exact, offline E2B generation for one Project lease."""

    def __init__(
        self,
        *,
        repository: SandboxStoreRepository,
        has_e2b_credential: bool,
        create_sandbox: SandboxCreate | None = None,
        connect_sandbox: SandboxConnect | None = None,
    ) -> None:
        self._repository = repository
        self._has_e2b_credential = has_e2b_credential
        self._create_sandbox = create_sandbox or AsyncSandbox.create
        self._connect_sandbox = connect_sandbox or AsyncSandbox.connect

    async def create(
        self,
        *,
        project_id: UUID,
        workspace_binding_version: int,
        lease_id: UUID,
        thread_id: UUID,
    ) -> ManagedProjectSandbox:
        self._require_credential()
        expected = await self._repository.get(project_id)
        remote: AsyncSandbox | None = None
        try:
            remote = await self._create_sandbox(
                secure=True,
                allow_internet_access=False,
                timeout=E2B_TIMEOUT_SECONDS,
            )
            if not await remote.is_running():
                raise RuntimeError("provider reported a non-running generation")
            record = await self._repository.create_generation(
                project_id=project_id,
                workspace_binding_version=workspace_binding_version,
                sandbox_id=remote.sandbox_id,
                lease_id=lease_id,
                thread_id=thread_id,
                expected=expected,
            )
        except SandboxRepositoryError:
            if remote is not None:
                await self._best_effort_kill(remote)
            raise
        except Exception as error:
            if remote is not None:
                await self._best_effort_kill(remote)
            raise ProjectSandboxLifecycleError("E2B_UNAVAILABLE") from error
        return ManagedProjectSandbox(
            record=record,
            sandbox=remote,
            backend=create_execution_backend(remote),
        )

    async def connect(self, record: SandboxGenerationRecord) -> ManagedProjectSandbox:
        current = await self._repository.get(record.project_id)
        if current != record or record.state not in {"running", "interrupted"}:
            raise ProjectSandboxLifecycleError("SANDBOX_SESSION_LOST")
        try:
            remote = await self._connect_sandbox(record.sandbox_id.get_secret_value())
        except Exception as error:
            raise ProjectSandboxLifecycleError("E2B_UNAVAILABLE") from error
        try:
            running = await remote.is_running()
        except Exception as error:
            raise ProjectSandboxLifecycleError("E2B_UNAVAILABLE") from error
        if not running:
            raise ProjectSandboxLifecycleError("SANDBOX_SESSION_LOST")
        return ManagedProjectSandbox(
            record=record,
            sandbox=remote,
            backend=create_execution_backend(remote),
        )

    async def mark_interrupted(
        self, record: SandboxGenerationRecord
    ) -> SandboxGenerationRecord:
        try:
            return await self._repository.transition(record, state="interrupted")
        except SandboxMappingConflict as error:
            raise ProjectSandboxLifecycleError("SANDBOX_SESSION_LOST") from error

    async def kill(self, record: SandboxGenerationRecord) -> SandboxGenerationRecord:
        """Kill only the exact mapped generation; leave failures blocked for cleanup."""

        try:
            cleanup_required = await self._repository.transition(
                record, state="cleanup_required"
            )
        except SandboxMappingConflict as error:
            raise ProjectSandboxLifecycleError("SANDBOX_SESSION_LOST") from error
        try:
            self._require_credential()
            remote = await self._connect_sandbox(record.sandbox_id.get_secret_value())
            if await remote.is_running():
                await remote.kill()
        except Exception as error:
            if isinstance(error, ProjectSandboxLifecycleError):
                raise
            raise ProjectSandboxLifecycleError("E2B_UNAVAILABLE") from error
        try:
            return await self._repository.transition(cleanup_required, state="killed")
        except SandboxMappingConflict as error:
            # Never clear a mapping that another lifecycle owner has replaced.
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

    def _require_credential(self) -> None:
        if not self._has_e2b_credential:
            raise ProjectSandboxLifecycleError("E2B_CREDENTIAL_MISSING")

    @staticmethod
    async def _best_effort_kill(remote: AsyncSandbox) -> None:
        try:
            await remote.kill()
        except Exception:
            # No Store mapping was accepted, so there is no exact generation to
            # expose or retry. The original safe failure remains authoritative.
            return
