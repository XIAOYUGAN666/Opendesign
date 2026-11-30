from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from src.agent.permission_profile.composition import (
    create_application_permission_profile_composition,
)
from src.agent.permission_profile.repository import (
    PermissionProfileError,
    PermissionProfileRepository,
)


class Store:
    def __init__(self):
        self.value = None
        self.fail_after_write = False

    async def aget(self, *_):
        return SimpleNamespace(value=self.value) if self.value else None

    async def aput(self, _namespace, _key, value, *, index):
        assert index is False
        self.value = value
        if self.fail_after_write:
            raise OSError("lost acknowledgement")


@pytest.mark.asyncio
async def test_default_change_does_not_mutate_frozen_profile_or_require_resources():
    service = create_application_permission_profile_composition().service(
        PermissionProfileRepository(Store())
    )
    frozen = await service.get_or_initialize()
    updated = await service.update("full_access", frozen.revision)
    assert frozen.profile == "ask_user"
    assert updated.profile == "full_access"
    assert updated.revision == frozen.revision + 1
    assert (await service.get_snapshot()).storage_value() == {
        "record": updated.storage_value()
    }


@pytest.mark.asyncio
async def test_concurrent_writers_share_compare_and_set_authority():
    composition = create_application_permission_profile_composition()
    repository = PermissionProfileRepository(Store())
    first, second = composition.service(repository), composition.service(repository)
    current = await first.get_or_initialize()
    results = await asyncio.gather(
        first.update("full_access", current.revision),
        second.update("auto_review", current.revision),
        return_exceptions=True,
    )
    assert sum(isinstance(result, PermissionProfileError) for result in results) == 1
    assert (
        next(
            result for result in results if isinstance(result, PermissionProfileError)
        ).category
        == "PERMISSION_PROFILE_CONFLICT"
    )
    assert (await second.get_snapshot()).record.revision == current.revision + 1


@pytest.mark.asyncio
async def test_unknown_write_outcome_is_reconciled_by_authoritative_read():
    store = Store()
    service = create_application_permission_profile_composition().service(
        PermissionProfileRepository(store)
    )
    current = await service.get_or_initialize()
    store.fail_after_write = True
    with pytest.raises(PermissionProfileError, match="PERMISSION_PROFILE_UNAVAILABLE"):
        await service.update("full_access", current.revision)
    persisted = (await service.get_snapshot()).record
    assert persisted.profile == "full_access"
    store.fail_after_write = False
    assert (await service.update("ask_user", persisted.revision)).profile == "ask_user"
