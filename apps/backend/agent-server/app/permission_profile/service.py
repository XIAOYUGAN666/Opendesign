from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol

from app.permission_profile.admission import ApplicationAdmissionCoordinator
from app.permission_profile.repository import (
    PermissionProfileError,
    PermissionProfileRepository,
)
from app.permission_profile.types import (
    ApplicationPermissionProfile,
    ApplicationPermissionProfileSnapshot,
    PermissionProfile,
    PermissionProfileErrorCategory,
    PermissionProfileTransitionSnapshot,
)


class SandboxProfileTransitionPort(Protocol):
    async def prepare(
        self, current: PermissionProfile, target: PermissionProfile
    ) -> None: ...


class Phase4OfflineProfileTransitionPort:
    """Reject Phase 5-only network posture transitions before Store mutation."""

    async def prepare(
        self, current: PermissionProfile, target: PermissionProfile
    ) -> None:
        if "full_access" in {current, target}:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE")


class ApplicationPermissionProfileService:
    """Serialize the authority record while exposing non-authoritative transition state."""

    def __init__(
        self,
        repository: PermissionProfileRepository,
        coordinator: ApplicationAdmissionCoordinator,
        transition_port: SandboxProfileTransitionPort,
        *,
        now: Callable[[], datetime] | None = None,
        writer_lock: asyncio.Lock | None = None,
    ) -> None:
        self._repository = repository
        self._coordinator = coordinator
        self._transition_port = transition_port
        self._now = now or (lambda: datetime.now(UTC))
        self._writer_lock = writer_lock or asyncio.Lock()

    async def get_or_initialize(self) -> ApplicationPermissionProfile:
        async with self._writer_lock:
            return await self._read_or_initialize()

    async def get_snapshot(self) -> ApplicationPermissionProfileSnapshot:
        """Read the record without waiting behind potentially remote transition work."""

        current = await self._repository.get()
        if current is None:
            current = await self.get_or_initialize()
        admission = await self._coordinator.snapshot()
        if admission.phase == "startup":
            await self._coordinator.reconcile(current.revision)
            admission = await self._coordinator.snapshot()
        return ApplicationPermissionProfileSnapshot(
            record=current,
            transition=PermissionProfileTransitionSnapshot(
                schemaVersion=1,
                state={
                    "startup": "transitioning",
                    "open": "ready",
                    "transition": "transitioning",
                    "recovery_required": "recovery_required",
                }[admission.phase],
                targetProfile=admission.target_profile,
                errorCategory=admission.error_category,
            ),
        )

    async def update(
        self, profile: PermissionProfile, expected_revision: int
    ) -> ApplicationPermissionProfile:
        async with self._writer_lock:
            return await self._update_locked(profile, expected_revision)

    async def reset(self, expected_revision: int) -> ApplicationPermissionProfile:
        async with self._writer_lock:
            return await self._update_locked("ask_user", expected_revision)

    async def _update_locked(
        self, profile: PermissionProfile, expected_revision: int
    ) -> ApplicationPermissionProfile:
        current = await self._read_or_initialize()
        if current.revision != expected_revision:
            raise PermissionProfileError("PERMISSION_PROFILE_CONFLICT")
        if _is_network_posture_change(current.profile, profile):
            tickets = await self._coordinator.begin_network_transition(
                current.revision, profile
            )
            if tickets:
                await self._coordinator.reopen_unchanged(current.revision)
                raise PermissionProfileError("PERMISSION_PROFILE_BUSY")
            try:
                await self._transition_port.prepare(current.profile, profile)
            except PermissionProfileError as error:
                await self._handle_transition_error(error, profile, current.revision)
                raise
            except Exception as error:
                await self._coordinator.mark_recovery_required(
                    "PERMISSION_PROFILE_UNAVAILABLE", profile
                )
                raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE") from error
        else:
            await self._coordinator.begin_same_posture_write(current.revision)

        replacement = ApplicationPermissionProfile(
            profile=profile,
            revision=current.revision + 1,
            schemaVersion=1,
            updatedAt=self._now(),
        )
        try:
            await self._repository.put(replacement)
        except PermissionProfileError:
            await self._coordinator.mark_recovery_required(
                "PERMISSION_PROFILE_UNAVAILABLE", profile
            )
            raise
        except Exception as error:
            await self._coordinator.mark_recovery_required(
                "PERMISSION_PROFILE_UNAVAILABLE", profile
            )
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE") from error
        await self._coordinator.commit_revision(replacement.revision)
        return replacement

    async def _handle_transition_error(
        self,
        error: PermissionProfileError,
        target: PermissionProfile,
        current_revision: int,
    ) -> None:
        if error.category == "PERMISSION_PROFILE_BUSY":
            await self._coordinator.reopen_unchanged(current_revision)
            return
        category = _safe_transition_category(error.category)
        await self._coordinator.mark_recovery_required(category, target)

    async def _read_or_initialize(self) -> ApplicationPermissionProfile:
        current = await self._repository.get()
        if current is not None:
            await self._coordinator.reconcile(current.revision)
            return current

        await self._coordinator.close_for_write()
        record = ApplicationPermissionProfile(
            profile="ask_user",
            revision=1,
            schemaVersion=1,
            updatedAt=self._now(),
        )
        try:
            await self._repository.put(record)
        except Exception as error:
            await self._coordinator.mark_recovery_required(
                "PERMISSION_PROFILE_UNAVAILABLE"
            )
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE") from error
        await self._coordinator.commit_revision(record.revision)
        return record


def _is_network_posture_change(
    current: PermissionProfile, target: PermissionProfile
) -> bool:
    return (current == "full_access") != (target == "full_access")


def _safe_transition_category(category: str) -> PermissionProfileErrorCategory:
    if category in {"PERMISSION_PROFILE_BUSY", "SANDBOX_CLEANUP_REQUIRED"}:
        return category
    return "PERMISSION_PROFILE_UNAVAILABLE"
