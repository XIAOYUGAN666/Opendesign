from __future__ import annotations

import asyncio
from dataclasses import dataclass
from uuid import UUID, uuid4

from app.permission_profile.repository import PermissionProfileError
from app.permission_profile.types import ApplicationPermissionProfile


@dataclass(frozen=True, slots=True)
class AdmissionTicket:
    ticket_id: UUID
    logical_run_id: UUID
    profile: ApplicationPermissionProfile


class ApplicationAdmissionCoordinator:
    """Single-process admission owner shared by profile mutation and graph execution."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._is_open = False
        self._revision: int | None = None
        self._tickets: dict[UUID, AdmissionTicket] = {}

    async def admit(
        self, logical_run_id: UUID, profile: ApplicationPermissionProfile
    ) -> AdmissionTicket:
        async with self._lock:
            if not self._is_open or self._revision != profile.revision:
                raise PermissionProfileError("PERMISSION_PROFILE_BUSY")
            ticket = AdmissionTicket(
                ticket_id=uuid4(), logical_run_id=logical_run_id, profile=profile
            )
            self._tickets[ticket.ticket_id] = ticket
            return ticket

    async def release(self, ticket: AdmissionTicket) -> None:
        async with self._lock:
            self._tickets.pop(ticket.ticket_id, None)

    async def close_for_write(self) -> None:
        async with self._lock:
            self._is_open = False

    async def commit_revision(self, revision: int) -> None:
        if revision < 1:
            raise ValueError("revision must be positive")
        async with self._lock:
            self._revision = revision
            self._is_open = True

    async def reconcile(self, revision: int) -> None:
        """Open only after a valid authoritative record has been read."""

        await self.commit_revision(revision)
