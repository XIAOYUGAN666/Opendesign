from __future__ import annotations

from typing import Any, Protocol

from app.permission_profile.repository import PermissionProfileError
from app.permission_profile.types import PermissionProfile
from app.project_runtime.sandbox.repository import (
    LegacyProjectSandboxGenerationRecord,
    LegacySandboxGenerationRecord,
    SandboxStoreRepository,
)


class UnresolvedLeasePort(Protocol):
    async def list_unresolved_workspace_run_leases(self) -> tuple[Any, ...]: ...


class ProjectRuntimeProfileTransitionPort:
    """Quiesce Project Runtime before committing a new network posture.

    An interrupted offline session is quiescent, but remains recoverable. It is
    carried across the profile revision change and its exact generation is kept
    for the explicit recovery owner.
    """

    def __init__(
        self,
        *,
        api: UnresolvedLeasePort,
        repository: SandboxStoreRepository,
        lifecycle: Any,
    ) -> None:
        self._api = api
        self._repository = repository
        self._lifecycle = lifecycle

    async def prepare(self, current: PermissionProfile, target: PermissionProfile) -> None:
        if (current == "full_access") == (target == "full_access"):
            return
        try:
            leases = await self._api.list_unresolved_workspace_run_leases()
        except Exception as error:
            raise PermissionProfileError("SANDBOX_CLEANUP_REQUIRED") from error
        blocking_leases = tuple(
            lease for lease in leases if _lease_blocks_transition(lease)
        )
        if blocking_leases:
            raise PermissionProfileError("PERMISSION_PROFILE_BUSY")
        interrupted_leases = {
            lease.lease_id: lease
            for lease in leases
            if getattr(lease, "state", None) == "interrupted"
            and getattr(lease, "lease_id", None) is not None
        }
        try:
            records = await self._repository.list_for_recovery()
            for record in records:
                if record.state == "disposed":
                    continue
                if isinstance(
                    record,
                    (LegacySandboxGenerationRecord, LegacyProjectSandboxGenerationRecord),
                ):
                    # Legacy Project mappings are read only by the legacy recovery owner.
                    raise PermissionProfileError("SANDBOX_CLEANUP_REQUIRED")
                if _matches_preserved_interrupted_lease(record, interrupted_leases):
                    # Interrupted offline work is no longer executing. Keep its exact
                    # generation so the user can recover it after the profile changes;
                    # silently killing it here would discard recoverable user work.
                    continue
                await self._lifecycle.kill(record)
        except PermissionProfileError:
            raise
        except Exception as error:
            raise PermissionProfileError("SANDBOX_CLEANUP_REQUIRED") from error


def _lease_blocks_transition(lease: Any) -> bool:
    # Fail closed for a future/invalid state. Only an explicitly interrupted
    # lease is quiescent enough to carry across the profile revision.
    return getattr(lease, "state", None) != "interrupted"


def _matches_preserved_interrupted_lease(
    record: Any, leases: dict[Any, Any]
) -> bool:
    if record.state != "idle" or record.lease_id is None:
        return False
    lease = leases.get(record.lease_id)
    if lease is None or lease.sandbox_generation is None:
        return False
    return (
        record.project_id == lease.project_id
        and record.thread_id == lease.thread_id
        and record.workspace_binding_version == lease.workspace_binding_version
        and record.generation == lease.sandbox_generation
        and record.network_mode == "offline"
    )
