from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Literal
from uuid import UUID, uuid4

from app.permission_profile.repository import PermissionProfileError
from app.permission_profile.types import (
    ApplicationPermissionProfile,
    PermissionProfile,
    PermissionProfileErrorCategory,
)

AdmissionPhase = Literal["startup", "open", "transition", "recovery_required"]


@dataclass(frozen=True, slots=True)
class AdmissionTicket:
    ticket_id: UUID
    logical_run_id: UUID
    profile: ApplicationPermissionProfile


@dataclass(frozen=True, slots=True)
class ApplicationAdmissionSnapshot:
    phase: AdmissionPhase
    revision: int | None
    target_profile: PermissionProfile | None
    error_category: PermissionProfileErrorCategory | None
    active_ticket_count: int


class ApplicationAdmissionCoordinator:
    """One process-local admission state machine shared by profile and graph owners."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._phase: AdmissionPhase = "startup"
        self._revision: int | None = None
        self._target_profile: PermissionProfile | None = None
        self._error_category: PermissionProfileErrorCategory | None = None
        self._tickets: dict[UUID, AdmissionTicket] = {}

    async def admit(
        self, logical_run_id: UUID, profile: ApplicationPermissionProfile
    ) -> AdmissionTicket:
        async with self._lock:
            if self._phase != "open" or self._revision != profile.revision:
                raise PermissionProfileError("PERMISSION_PROFILE_BUSY")
            ticket = AdmissionTicket(
                ticket_id=uuid4(), logical_run_id=logical_run_id, profile=profile
            )
            self._tickets[ticket.ticket_id] = ticket
            return ticket

    async def release(self, ticket: AdmissionTicket) -> None:
        async with self._lock:
            self._tickets.pop(ticket.ticket_id, None)

    async def begin_same_posture_write(self, expected_revision: int) -> None:
        async with self._lock:
            self._require_open_revision(expected_revision)
            self._phase = "transition"
            self._target_profile = None
            self._error_category = None

    async def begin_network_transition(
        self, expected_revision: int, target_profile: PermissionProfile
    ) -> int:
        async with self._lock:
            if self._phase == "recovery_required":
                if self._revision != expected_revision or self._tickets:
                    raise PermissionProfileError("PERMISSION_PROFILE_BUSY")
            else:
                self._require_open_revision(expected_revision)
            self._phase = "transition"
            self._target_profile = target_profile
            self._error_category = None
            return len(self._tickets)

    async def reopen_unchanged(self, revision: int) -> None:
        if revision < 1:
            raise ValueError("revision must be positive")
        async with self._lock:
            self._phase = "open"
            self._revision = revision
            self._target_profile = None
            self._error_category = None

    async def commit_revision(self, revision: int) -> None:
        await self.reopen_unchanged(revision)

    async def mark_recovery_required(
        self,
        category: PermissionProfileErrorCategory,
        target_profile: PermissionProfile | None = None,
    ) -> None:
        async with self._lock:
            self._phase = "recovery_required"
            self._target_profile = target_profile
            self._error_category = category

    async def snapshot(self) -> ApplicationAdmissionSnapshot:
        async with self._lock:
            return ApplicationAdmissionSnapshot(
                phase=self._phase,
                revision=self._revision,
                target_profile=self._target_profile,
                error_category=self._error_category,
                active_ticket_count=len(self._tickets),
            )

    async def close_for_write(self) -> None:
        """Compatibility close used only while the first authoritative record is written."""

        async with self._lock:
            self._phase = "transition"
            self._target_profile = None
            self._error_category = None

    async def reconcile(self, revision: int) -> None:
        """Open a fresh process only after a valid authoritative record has been read."""

        if revision < 1:
            raise ValueError("revision must be positive")
        async with self._lock:
            if self._phase == "startup":
                self._phase = "open"
                self._revision = revision
                self._target_profile = None
                self._error_category = None

    def _require_open_revision(self, expected_revision: int) -> None:
        if self._phase != "open" or self._revision != expected_revision:
            raise PermissionProfileError("PERMISSION_PROFILE_BUSY")
