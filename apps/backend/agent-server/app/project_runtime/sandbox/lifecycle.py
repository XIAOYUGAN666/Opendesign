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
    LegacyProjectSandboxGenerationRecord,
    SandboxGenerationRecord,
    SandboxMappingConflict,
    SandboxNetworkMode,
    SandboxRepositoryError,
    SandboxStoreRepository,
)
from app.project_runtime.sandbox.template import (
    SandboxTemplateError,
    TemplateIdentity,
    load_template_identity,
)
from app.project_runtime.sandbox.policy import SandboxRetentionPolicy

SandboxCreate = Callable[..., Awaitable[AsyncSandbox]]
SandboxConnect = Callable[..., Awaitable[AsyncSandbox]]
_ACQUIRE_LOCKS: dict[str, asyncio.Lock] = {}
_LIVE_CAP_LOCK = asyncio.Lock()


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
        template_identity: TemplateIdentity | None = None,
        retention_policy: SandboxRetentionPolicy | None = None,
    ) -> None:
        self._repository = repository
        self._has_e2b_credential = has_e2b_credential
        self._create_sandbox = create_sandbox or AsyncSandbox.create
        self._connect_sandbox = connect_sandbox or AsyncSandbox.connect
        self._discovery = discovery or SandboxDiscovery()
        self._template_identity = (
            template_identity if template_identity is not None else load_template_identity()
        )
        self._retention_policy = (
            retention_policy
            if retention_policy is not None
            else SandboxRetentionPolicy.from_environment()
        )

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
        policy = self._require_retention_policy()
        template = self._require_template_identity()
        async with _LIVE_CAP_LOCK:
            await self._ensure_live_capacity(policy)
            expected = await self._repository.get(project_id, thread_id)
            reservation = await self._repository.reserve_generation(
                project_id=project_id,
                workspace_binding_version=workspace_binding_version,
                lease_id=lease_id,
                thread_id=thread_id,
                network_mode=network_mode,
                permission_profile_revision=permission_profile_revision,
                template_id=template.template_id,
                template_fingerprint=template.fingerprint,
                expected=expected,
            )
        remote: AsyncSandbox | None = None
        try:
            remote = await self._create_sandbox(
                template=template.template_id,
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

    async def acquire(
        self,
        *,
        project_id: UUID,
        thread_id: UUID,
        workspace_binding_version: int,
        lease_id: UUID,
        network_mode: SandboxNetworkMode,
        permission_profile_revision: int,
    ) -> ManagedProjectSandbox:
        """Connect or create one compatible generation for this exact conversation."""

        self._require_credential()
        self._require_retention_policy()
        identity = self._require_template_identity()
        key = f"{project_id}:{thread_id}"
        async with _ACQUIRE_LOCKS.setdefault(key, asyncio.Lock()):
            record = await self._repository.get(project_id, thread_id)
            if record is not None and record.state == "creating":
                record = await self.reconcile_unknown_create(record)
            compatible = record is not None and (
                record.workspace_binding_version == workspace_binding_version
                and record.network_mode == network_mode
                and record.permission_profile_revision == permission_profile_revision
                and record.template_id == identity.template_id
                and record.template_fingerprint == identity.fingerprint
            )
            if record is not None and record.state in {"active", "idle"} and compatible:
                if record.state == "active" and record.lease_id != lease_id:
                    raise ProjectSandboxLifecycleError("PROJECT_WORKSPACE_BUSY")
                managed = await self.connect(
                    record,
                    expected_network_mode=network_mode,
                    expected_profile_revision=permission_profile_revision,
                )
                if record.state == "idle":
                    rebound = await self._repository.rebind_run(record, lease_id=lease_id)
                    managed = ManagedProjectSandbox(
                        record=rebound,
                        sandbox=managed.sandbox,
                        backend=managed.backend,
                    )
                set_timeout = getattr(managed.sandbox, "set_timeout", None)
                if callable(set_timeout):
                    await set_timeout(E2B_TIMEOUT_SECONDS)
                return managed
            if record is not None:
                if record.state in {"active", "idle", "disposing", "quarantined"}:
                    if record.state == "active":
                        raise ProjectSandboxLifecycleError("PROJECT_WORKSPACE_BUSY")
                    record = await self.kill(record)
                elif record.state != "disposed":
                    raise ProjectSandboxLifecycleError("SANDBOX_CLEANUP_REQUIRED")
            return await self.create(
                project_id=project_id,
                thread_id=thread_id,
                workspace_binding_version=workspace_binding_version,
                lease_id=lease_id,
                network_mode=network_mode,
                permission_profile_revision=permission_profile_revision,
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
        template = self._require_template_identity()
        if (
            record.template_id != template.template_id
            or record.template_fingerprint != template.fingerprint
        ):
            raise ProjectSandboxLifecycleError("SANDBOX_SESSION_LOST")
        current = await self._repository.get(record.project_id, record.thread_id)
        if current != record or record.state not in {"active", "idle"}:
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
        if record.state not in {"creating", "quarantined"}:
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
        try:
            return await self._repository.mark_idle(record, keep_lease=True)
        except SandboxMappingConflict as error:
            raise ProjectSandboxLifecycleError("SANDBOX_SESSION_LOST") from error

    async def mark_idle(
        self, record: SandboxGenerationRecord
    ) -> SandboxGenerationRecord:
        try:
            return await self._repository.mark_idle(record)
        except SandboxMappingConflict as error:
            raise ProjectSandboxLifecycleError("SANDBOX_SESSION_LOST") from error

    async def kill(self, record: SandboxGenerationRecord) -> SandboxGenerationRecord:
        """Kill-confirm only one mapped generation and preserve ambiguity for recovery."""

        if record.state == "disposed":
            return record
        if record.sandbox_id is None:
            await self._mark_recovery(record)
            raise ProjectSandboxLifecycleError("SANDBOX_CLEANUP_REQUIRED")
        cleanup_required = record
        if record.state != "disposing":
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
            try:
                cleanup_required = await self._repository.schedule_cleanup_retry(
                    cleanup_required
                )
            except SandboxRepositoryError:
                pass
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

    async def verify_provider_identity(self, record: SandboxGenerationRecord) -> bool:
        """Confirm an exact stored ID still carries this generation's E2B marker."""
        if record.sandbox_id is None:
            return False
        self._require_credential()
        try:
            sandbox_id = record.sandbox_id.get_secret_value()
            remote = await self._connect_sandbox(sandbox_id)
            info = await remote.get_info()
        except Exception:
            return False
        metadata = getattr(info, "metadata", None)
        return bool(
            getattr(info, "sandbox_id", None) == sandbox_id
            and isinstance(metadata, dict)
            and metadata
            == creation_metadata(record.creation_correlation_id)
        )

    async def dispose_unknown_create(
        self, record: SandboxGenerationRecord
    ) -> bool:
        """Resolve a failed pre-workspace create by its unique creation marker."""
        if record.state != "quarantined" or record.sandbox_id is not None:
            return False
        self._require_credential()
        try:
            sandbox_id = await self._discovery.find_unique(record.creation_correlation_id)
        except SandboxDiscoveryError:
            try:
                await self._repository.schedule_cleanup_retry(record)
            except SandboxRepositoryError:
                pass
            return False
        if sandbox_id is None:
            return False
        try:
            remote = await self._connect_sandbox(sandbox_id)
            info = await remote.get_info()
            if (
                getattr(info, "sandbox_id", None) != sandbox_id
                or getattr(info, "metadata", None)
                != creation_metadata(record.creation_correlation_id)
            ):
                try:
                    await self._repository.schedule_cleanup_retry(record)
                except SandboxRepositoryError:
                    pass
                return False
            disposing = await self._repository.resolve_quarantined_creation(
                record, sandbox_id=sandbox_id
            )
            await self.kill(disposing)
            return True
        except Exception:
            try:
                await self._repository.schedule_cleanup_retry(record)
            except SandboxRepositoryError:
                pass
            return False

    async def verify_legacy_provider_identity(
        self, record: LegacyProjectSandboxGenerationRecord
    ) -> bool:
        if record.sandbox_id is None:
            return False
        self._require_credential()
        try:
            sandbox_id = record.sandbox_id.get_secret_value()
            remote = await self._connect_sandbox(sandbox_id)
            info = await remote.get_info()
        except Exception:
            return False
        return bool(
            getattr(info, "sandbox_id", None) == sandbox_id
            and getattr(info, "metadata", None)
            == creation_metadata(record.creation_correlation_id)
        )

    async def kill_legacy(
        self, record: LegacyProjectSandboxGenerationRecord
    ) -> LegacyProjectSandboxGenerationRecord:
        if record.state == "killed":
            return record
        if record.sandbox_id is None:
            raise ProjectSandboxLifecycleError("SANDBOX_CLEANUP_REQUIRED")
        cleanup = record
        if record.state != "cleanup_required":
            cleanup = await self._repository.mark_legacy_cleanup_required(record)
        try:
            self._require_credential()
            sandbox_id = cleanup.sandbox_id
            if sandbox_id is None or not await self.verify_legacy_provider_identity(cleanup):
                raise ProjectSandboxLifecycleError("SANDBOX_CLEANUP_REQUIRED")
            remote = await self._connect_sandbox(sandbox_id.get_secret_value())
            if await remote.is_running():
                await remote.kill()
            if await remote.is_running():
                raise ProjectSandboxLifecycleError("SANDBOX_CLEANUP_REQUIRED")
        except SandboxNotFoundException:
            pass
        except Exception as error:
            try:
                await self._repository.mark_legacy_cleanup_required(cleanup)
            except SandboxRepositoryError:
                pass
            if isinstance(error, ProjectSandboxLifecycleError):
                raise
            raise ProjectSandboxLifecycleError("SANDBOX_CLEANUP_REQUIRED") from error
        try:
            return await self._repository.mark_legacy_killed(cleanup)
        except SandboxRepositoryError as error:
            raise ProjectSandboxLifecycleError("SANDBOX_CLEANUP_REQUIRED") from error

    async def dispose_legacy_unknown_create(
        self, record: LegacyProjectSandboxGenerationRecord
    ) -> bool:
        if record.state != "creating" or record.sandbox_id is not None:
            return False
        self._require_credential()
        try:
            sandbox_id = await self._discovery.find_unique(record.creation_correlation_id)
        except SandboxDiscoveryError:
            return False
        if sandbox_id is None:
            await self._repository.mark_legacy_killed(record)
            return True
        cleanup = await self._repository.mark_legacy_cleanup_required(
            record, sandbox_id=sandbox_id
        )
        await self.kill_legacy(cleanup)
        return True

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

    async def _ensure_live_capacity(self, policy: SandboxRetentionPolicy) -> None:
        records = await self._repository.list_for_recovery()
        occupied = sum(
            1
            for record in records
            if record.state not in {"disposed", "killed"}
            and (
                isinstance(record, SandboxGenerationRecord)
                or getattr(record, "sandbox_id", None) is not None
                or record.state == "creating"
            )
        )
        if occupied >= policy.max_live_instances:
            raise ProjectSandboxLifecycleError("SANDBOX_CAPACITY_EXHAUSTED")

    def _require_retention_policy(self) -> SandboxRetentionPolicy:
        if self._retention_policy is None:
            raise ProjectSandboxLifecycleError("SANDBOX_RETENTION_POLICY_REQUIRED")
        return self._retention_policy

    def _require_template_identity(self) -> TemplateIdentity:
        if self._template_identity is None:
            raise ProjectSandboxLifecycleError("SANDBOX_TEMPLATE_UNAVAILABLE")
        try:
            return self._template_identity
        except SandboxTemplateError as error:
            raise ProjectSandboxLifecycleError(error.category) from error
