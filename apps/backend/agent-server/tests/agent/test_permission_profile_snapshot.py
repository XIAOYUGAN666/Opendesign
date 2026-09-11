from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.permission_profile.admission import ApplicationAdmissionCoordinator
from app.permission_profile.repository import (
    PermissionProfileError,
    PermissionProfileRepository,
)
from app.permission_profile.service import ApplicationPermissionProfileService
from app.permission_profile.types import (
    ApplicationPermissionProfile,
    ApplicationPermissionProfileSnapshot,
)


class MemoryStore:
    def __init__(self) -> None:
        self.item: object | None = None
        self.put_calls = 0

    async def aget(self, _namespace, _key):
        return self.item

    async def aput(self, _namespace, _key, value, *, index=None) -> None:
        assert index is False
        self.put_calls += 1
        self.item = SimpleNamespace(value=dict(value))


class RecordingTransitionPort:
    def __init__(self, error: PermissionProfileError | None = None) -> None:
        self.error = error
        self.calls: list[tuple[str, str]] = []

    async def prepare(self, current: str, target: str) -> None:
        self.calls.append((current, target))
        if self.error is not None:
            raise self.error


def _service(
    store: MemoryStore,
    coordinator: ApplicationAdmissionCoordinator,
    port: RecordingTransitionPort,
) -> ApplicationPermissionProfileService:
    return ApplicationPermissionProfileService(
        PermissionProfileRepository(store),
        coordinator,
        port,
        now=lambda: datetime(2026, 9, 12, tzinfo=UTC),
    )


@pytest.mark.asyncio
async def test_admission_snapshot_tracks_closed_transition_and_release_without_retaining_lock() -> None:
    """Holding the coordinator lock through cleanup would deadlock a run release."""

    coordinator = ApplicationAdmissionCoordinator()
    profile = ApplicationPermissionProfile(
        profile="ask_user",
        revision=3,
        schemaVersion=1,
        updatedAt="2026-09-12T00:00:00Z",
    )
    assert (await coordinator.snapshot()).phase == "startup"
    await coordinator.reconcile(profile.revision)
    ticket = await coordinator.admit(uuid4(), profile)

    assert await coordinator.begin_network_transition(3, "full_access") == 1
    transition = await coordinator.snapshot()
    assert (transition.phase, transition.revision, transition.target_profile) == (
        "transition",
        3,
        "full_access",
    )
    await coordinator.release(ticket)
    assert (await coordinator.snapshot()).active_ticket_count == 0
    await coordinator.reopen_unchanged(3)
    assert (await coordinator.snapshot()).phase == "open"


@pytest.mark.asyncio
async def test_same_posture_write_keeps_old_ticket_frozen_and_new_admission_on_new_revision() -> None:
    """Cancelling an Ask ticket during an Ask-to-Auto write would discard user work."""

    store = MemoryStore()
    coordinator = ApplicationAdmissionCoordinator()
    port = RecordingTransitionPort()
    service = _service(store, coordinator, port)
    first = await service.get_or_initialize()
    old_ticket = await coordinator.admit(uuid4(), first)

    updated = await service.update("auto_review", expected_revision=first.revision)
    new_ticket = await coordinator.admit(uuid4(), updated)

    assert old_ticket.profile == first
    assert new_ticket.profile == updated
    assert port.calls == []
    await coordinator.release(old_ticket)
    await coordinator.release(new_ticket)


@pytest.mark.asyncio
async def test_network_transition_with_ticket_returns_busy_before_port_or_store_mutation() -> None:
    """Starting remote cleanup with a live ticket would change its frozen network posture."""

    store = MemoryStore()
    coordinator = ApplicationAdmissionCoordinator()
    port = RecordingTransitionPort()
    service = _service(store, coordinator, port)
    current = await service.get_or_initialize()
    ticket = await coordinator.admit(uuid4(), current)

    with pytest.raises(PermissionProfileError, match="PERMISSION_PROFILE_BUSY"):
        await service.update("full_access", expected_revision=current.revision)

    assert port.calls == []
    assert store.put_calls == 1
    assert await coordinator.admit(uuid4(), current)
    await coordinator.release(ticket)


@pytest.mark.asyncio
async def test_cleanup_uncertainty_preserves_old_record_and_returns_strict_recovery_snapshot() -> None:
    """Replacing Full/Ask optimistically after a cleanup error would lie to the UI."""

    store = MemoryStore()
    coordinator = ApplicationAdmissionCoordinator()
    port = RecordingTransitionPort(PermissionProfileError("SANDBOX_CLEANUP_REQUIRED"))
    service = _service(store, coordinator, port)
    current = await service.get_or_initialize()

    with pytest.raises(PermissionProfileError, match="SANDBOX_CLEANUP_REQUIRED"):
        await service.update("full_access", expected_revision=current.revision)

    snapshot = await service.get_snapshot()
    assert snapshot.record == current
    assert snapshot.transition.state == "recovery_required"
    assert snapshot.transition.error_category == "SANDBOX_CLEANUP_REQUIRED"
    with pytest.raises(PermissionProfileError, match="PERMISSION_PROFILE_BUSY"):
        await coordinator.admit(uuid4(), current)


def test_transport_snapshot_is_strict_and_keeps_profile_authority_nested() -> None:
    """Flattening status into a writable profile record would create a second authority."""

    payload = {
        "record": {
            "profile": "full_access",
            "revision": 5,
            "schemaVersion": 1,
            "updatedAt": "2026-09-12T00:00:00Z",
        },
        "transition": {
            "schemaVersion": 1,
            "state": "recovery_required",
            "targetProfile": None,
            "errorCategory": "SANDBOX_CLEANUP_REQUIRED",
        },
    }
    snapshot = ApplicationPermissionProfileSnapshot.model_validate(payload)

    assert snapshot.storage_value() == payload
    with pytest.raises(ValidationError):
        ApplicationPermissionProfileSnapshot.model_validate({**payload, "extra": True})
