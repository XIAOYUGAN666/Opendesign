from __future__ import annotations

from typing import Any, Protocol

from app.permission_profile.repository import PermissionProfileError
from app.permission_profile.types import PermissionProfile
from app.project_runtime.sandbox.repository import (
    LegacySandboxGenerationRecord,
    SandboxStoreRepository,
)


class UnresolvedLeasePort(Protocol):
    async def list_unresolved_workspace_run_leases(self) -> tuple[Any, ...]: ...


class ProjectRuntimeProfileTransitionPort:
    """Quiesce Project Runtime before the profile owner can commit a new posture."""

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
        if leases:
            raise PermissionProfileError("PERMISSION_PROFILE_BUSY")
        try:
            records = await self._repository.list_for_recovery()
            for record in records:
                if record.state == "killed":
                    continue
                if isinstance(record, LegacySandboxGenerationRecord):
                    # v1 lacks profile revision/correlation. Task 6 recovery owns its
                    # exact-id cleanup; never pretend an arbitrary legacy mapping is safe.
                    raise PermissionProfileError("SANDBOX_CLEANUP_REQUIRED")
                await self._lifecycle.kill(record)
        except PermissionProfileError:
            raise
        except Exception as error:
            raise PermissionProfileError("SANDBOX_CLEANUP_REQUIRED") from error
