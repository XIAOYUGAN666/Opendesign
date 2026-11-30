from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime

from src.agent.permission_profile.repository import (
    PermissionProfileError,
    PermissionProfileRepository,
)
from src.agent.permission_profile.types import (
    ApplicationPermissionProfile,
    ApplicationPermissionProfileSnapshot,
    PermissionProfile,
)


class ApplicationPermissionProfileService:
    """Versioned defaults for new runs. Resource lifecycle never participates in writes."""

    def __init__(
        self,
        repository: PermissionProfileRepository,
        *,
        now: Callable[[], datetime] | None = None,
        writer_lock: asyncio.Lock | None = None,
    ) -> None:
        self._repository = repository
        self._now = now or (lambda: datetime.now(UTC))
        self._writer_lock = writer_lock or asyncio.Lock()

    async def get_or_initialize(self) -> ApplicationPermissionProfile:
        async with self._writer_lock:
            return await self._read_or_initialize()

    async def get_snapshot(self) -> ApplicationPermissionProfileSnapshot:
        return ApplicationPermissionProfileSnapshot(
            record=await self.get_or_initialize()
        )

    async def update(
        self, profile: PermissionProfile, expected_revision: int
    ) -> ApplicationPermissionProfile:
        async with self._writer_lock:
            current = await self._read_or_initialize()
            if current.revision != expected_revision:
                raise PermissionProfileError("PERMISSION_PROFILE_CONFLICT")
            replacement = ApplicationPermissionProfile(
                profile=profile,
                revision=current.revision + 1,
                schemaVersion=1,
                updatedAt=self._now(),
            )
            await self._put(replacement)
            return replacement

    async def reset(self, expected_revision: int) -> ApplicationPermissionProfile:
        return await self.update("ask_user", expected_revision)

    async def _read_or_initialize(self) -> ApplicationPermissionProfile:
        current = await self._repository.get()
        if current is not None:
            return current
        record = ApplicationPermissionProfile(
            profile="ask_user", revision=1, schemaVersion=1, updatedAt=self._now()
        )
        await self._put(record)
        return record

    async def _put(self, record: ApplicationPermissionProfile) -> None:
        try:
            await self._repository.put(record)
        except Exception as error:
            # An acknowledgement failure is reconciled by reading the Store.
            # Never retain a process-local state that blocks unrelated runs.
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE") from error
