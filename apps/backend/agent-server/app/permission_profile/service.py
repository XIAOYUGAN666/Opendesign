from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from app.permission_profile.admission import ApplicationAdmissionCoordinator
from app.permission_profile.repository import (
    PermissionProfileError,
    PermissionProfileRepository,
)
from app.permission_profile.types import ApplicationPermissionProfile, PermissionProfile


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
    """Serialize application-global profile initialization and mutation in one process."""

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

    async def update(
        self, profile: PermissionProfile, expected_revision: int
    ) -> ApplicationPermissionProfile:
        async with self._writer_lock:
            current = await self._read_or_initialize()
            if current.revision != expected_revision:
                raise PermissionProfileError("PERMISSION_PROFILE_CONFLICT")
            await self._transition_port.prepare(current.profile, profile)
            return await self._write_replacement(current, profile)

    async def reset(self, expected_revision: int) -> ApplicationPermissionProfile:
        async with self._writer_lock:
            current = await self._read_or_initialize()
            if current.revision != expected_revision:
                raise PermissionProfileError("PERMISSION_PROFILE_CONFLICT")
            await self._transition_port.prepare(current.profile, "ask_user")
            return await self._write_replacement(current, "ask_user")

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
        await self._repository.put(record)
        await self._coordinator.commit_revision(record.revision)
        return record

    async def _write_replacement(
        self, current: ApplicationPermissionProfile, profile: PermissionProfile
    ) -> ApplicationPermissionProfile:
        await self._coordinator.close_for_write()
        replacement = ApplicationPermissionProfile(
            profile=profile,
            revision=current.revision + 1,
            schemaVersion=1,
            updatedAt=self._now(),
        )
        await self._repository.put(replacement)
        await self._coordinator.commit_revision(replacement.revision)
        return replacement
