from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.permission_profile.admission import ApplicationAdmissionCoordinator
from app.permission_profile.repository import (
    PermissionProfileError,
    PermissionProfileRepository,
)
from app.permission_profile.service import (
    ApplicationPermissionProfileService,
    Phase4OfflineProfileTransitionPort,
)


class MemoryStore:
    def __init__(self) -> None:
        self.item: object | None = None
        self.fail_read = False
        self.fail_write = False

    async def aget(self, _namespace: tuple[str, ...], _key: str) -> object | None:
        if self.fail_read:
            raise OSError("fixture read failure")
        return self.item

    async def aput(
        self,
        _namespace: tuple[str, ...],
        _key: str,
        value: dict[str, object],
        index: object = None,
    ) -> None:
        assert index is False
        if self.fail_write:
            raise OSError("fixture write failure")
        self.item = SimpleNamespace(value=value)


def _service(
    store: MemoryStore,
    coordinator: ApplicationAdmissionCoordinator,
) -> ApplicationPermissionProfileService:
    return ApplicationPermissionProfileService(
        PermissionProfileRepository(store),
        coordinator,
        Phase4OfflineProfileTransitionPort(),
        now=lambda: datetime(2026, 9, 11, tzinfo=UTC),
    )


@pytest.mark.asyncio
async def test_initialize_restart_update_and_reset_keep_one_monotonic_global_record() -> None:
    """Replacing initialization or reset with a delete/no-op must fail this lifecycle."""

    store = MemoryStore()
    first = _service(store, ApplicationAdmissionCoordinator())

    initialized = await first.get_or_initialize()
    assert (initialized.profile, initialized.revision) == ("ask_user", 1)

    restarted = _service(store, ApplicationAdmissionCoordinator())
    assert await restarted.get_or_initialize() == initialized

    updated = await restarted.update("auto_review", expected_revision=1)
    assert (updated.profile, updated.revision) == ("auto_review", 2)

    reset = await restarted.reset(expected_revision=2)
    assert (reset.profile, reset.revision) == ("ask_user", 3)


@pytest.mark.asyncio
async def test_stale_writer_conflict_does_not_replace_the_authoritative_revision() -> None:
    """Dropping the exact revision compare would let a stale selector overwrite policy."""

    store = MemoryStore()
    service = _service(store, ApplicationAdmissionCoordinator())
    await service.get_or_initialize()
    assert (await service.update("auto_review", expected_revision=1)).revision == 2

    with pytest.raises(PermissionProfileError) as error:
        await service.reset(expected_revision=1)
    assert error.value.category == "PERMISSION_PROFILE_CONFLICT"
    assert (await service.get_or_initialize()).revision == 2


@pytest.mark.asyncio
async def test_full_access_transition_with_an_active_ticket_returns_busy_before_the_port() -> None:
    """Running cleanup with a frozen ticket would change its already admitted posture."""

    store = MemoryStore()
    coordinator = ApplicationAdmissionCoordinator()
    service = _service(store, coordinator)
    profile = await service.get_or_initialize()

    first_ticket = await coordinator.admit(uuid4(), profile)
    with pytest.raises(PermissionProfileError) as error:
        await service.update("full_access", expected_revision=profile.revision)
    assert error.value.category == "PERMISSION_PROFILE_BUSY"
    assert await service.get_or_initialize() == profile
    second_ticket = await coordinator.admit(uuid4(), profile)

    await coordinator.release(first_ticket)
    await coordinator.release(second_ticket)


@pytest.mark.asyncio
async def test_admission_closes_before_write_and_old_tickets_remain_frozen() -> None:
    """Opening admission during a profile write would mix revision and execution resources."""

    store = MemoryStore()
    coordinator = ApplicationAdmissionCoordinator()
    service = _service(store, coordinator)
    old_profile = await service.get_or_initialize()
    old_ticket = await coordinator.admit(uuid4(), old_profile)

    await coordinator.close_for_write()
    with pytest.raises(PermissionProfileError) as error:
        await coordinator.admit(uuid4(), old_profile)
    assert error.value.category == "PERMISSION_PROFILE_BUSY"
    assert old_ticket.profile == old_profile

    await coordinator.commit_revision(2)
    new_profile = old_profile.model_copy(update={"revision": 2})
    new_ticket = await coordinator.admit(uuid4(), new_profile)
    assert new_ticket.profile.revision == 2
    assert old_ticket.profile.revision == 1


@pytest.mark.asyncio
async def test_store_failure_keeps_admission_closed_until_explicit_recovery() -> None:
    """A reread alone cannot prove whether an uncertain write committed remotely."""

    store = MemoryStore()
    coordinator = ApplicationAdmissionCoordinator()
    service = _service(store, coordinator)
    profile = await service.get_or_initialize()
    store.fail_write = True

    with pytest.raises(PermissionProfileError) as error:
        await service.update("auto_review", expected_revision=1)
    assert error.value.category == "PERMISSION_PROFILE_UNAVAILABLE"
    with pytest.raises(PermissionProfileError) as blocked:
        await coordinator.admit(uuid4(), profile)
    assert blocked.value.category == "PERMISSION_PROFILE_BUSY"

    store.fail_write = False
    reconciled = await service.get_or_initialize()
    assert reconciled == profile
    assert (await service.get_snapshot()).transition.state == "recovery_required"
    with pytest.raises(PermissionProfileError, match="PERMISSION_PROFILE_BUSY"):
        await coordinator.admit(uuid4(), reconciled)


@pytest.mark.asyncio
async def test_admission_race_contract_is_repeatable_without_sleep_ordering() -> None:
    """A late run must never enter while a writer has admission closed."""

    coordinator = ApplicationAdmissionCoordinator()
    store = MemoryStore()
    profile = await _service(store, coordinator).get_or_initialize()

    for _ in range(20):
        ticket = await coordinator.admit(uuid4(), profile)
        await coordinator.close_for_write()
        with pytest.raises(PermissionProfileError, match="PERMISSION_PROFILE_BUSY"):
            await coordinator.admit(uuid4(), profile)
        assert ticket.profile.revision == profile.revision
        await coordinator.commit_revision(profile.revision)
        await coordinator.release(ticket)
