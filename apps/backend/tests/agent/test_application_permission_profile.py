from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import pytest
from pydantic import ValidationError

from src.agent.permission_profile.repository import (
    PermissionProfileError,
    PermissionProfileRepository,
    PublicPermissionProfileStoreAdapter,
)
from src.agent.permission_profile.types import (
    PROFILE_KEY,
    PROFILE_NAMESPACE,
    ApplicationPermissionProfile,
)


class FakeStore:
    def __init__(self, item: object = None, *, error: BaseException | None = None) -> None:
        self.item = item
        self.error = error
        self.writes: list[tuple[tuple[str, ...], str, dict[str, object], object]] = []

    async def aget(self, namespace: tuple[str, ...], key: str) -> object:
        assert (namespace, key) == (PROFILE_NAMESPACE, PROFILE_KEY)
        if self.error is not None:
            raise self.error
        return self.item

    async def aput(
        self,
        namespace: tuple[str, ...],
        key: str,
        value: dict[str, object],
        index: object = None,
    ) -> None:
        if self.error is not None:
            raise self.error
        self.writes.append((namespace, key, value, index))


class FakeSDKStore:
    def __init__(self, response: object = None) -> None:
        self.response = response
        self.writes: list[tuple[tuple[str, ...], str, dict[str, object], object]] = []

    async def get_item(self, namespace: tuple[str, ...], key: str) -> object:
        assert (namespace, key) == (PROFILE_NAMESPACE, PROFILE_KEY)
        return self.response

    async def put_item(
        self,
        namespace: tuple[str, ...],
        key: str,
        value: dict[str, object],
        *,
        index: object = None,
    ) -> None:
        self.writes.append((namespace, key, value, index))


class FakeSDKClient:
    def __init__(self, response: object = None) -> None:
        self.store = FakeSDKStore(response)


def _record() -> ApplicationPermissionProfile:
    return ApplicationPermissionProfile(
        profile="ask_user",
        revision=1,
        schemaVersion=1,
        updatedAt=datetime(2026, 9, 11, tzinfo=UTC),
    )


@pytest.mark.parametrize(
    "value",
    [
        {"profile": "ASK_USER", "revision": 1, "schemaVersion": 1, "updatedAt": "2026-09-11T00:00:00Z"},
        {"profile": "ask_user", "revision": 0, "schemaVersion": 1, "updatedAt": "2026-09-11T00:00:00Z"},
        {"profile": "ask_user", "revision": 1, "schemaVersion": 2, "updatedAt": "2026-09-11T00:00:00Z"},
        {"profile": "ask_user", "revision": 1, "schemaVersion": 1, "updatedAt": datetime(2026, 9, 11)},
        {"profile": "ask_user", "revision": 1, "schemaVersion": 1, "updatedAt": datetime(2026, 9, 11, tzinfo=timezone(timedelta(hours=8)))},
        {"profile": "ask_user", "revision": 1, "schemaVersion": 1, "updatedAt": "2026-09-11T00:00:00Z", "extra": True},
    ],
)
def test_profile_rejects_non_authoritative_wire_values(value: dict[str, Any]) -> None:
    """Rejecting malformed profile state prevents a Store value from widening authority."""

    with pytest.raises(ValidationError):
        ApplicationPermissionProfile.model_validate(value)


def test_profile_storage_value_is_exact_camel_case_authority_record() -> None:
    """A renamed or expanded Store projection must fail this authority boundary."""

    assert _record().storage_value() == {
        "profile": "ask_user",
        "revision": 1,
        "schemaVersion": 1,
        "updatedAt": "2026-09-11T00:00:00Z",
    }


@pytest.mark.asyncio
async def test_repository_round_trips_only_a_valid_record_and_uses_unindexed_storage() -> None:
    """Changing repository validation or Store indexing must fail closed."""

    store = FakeStore(type("Item", (), {"value": _record().storage_value()})())
    repository = PermissionProfileRepository(store)

    assert await repository.get() == _record()
    await repository.put(_record())

    assert store.writes == [
        (PROFILE_NAMESPACE, PROFILE_KEY, _record().storage_value(), False)
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "store",
    [
        FakeStore(),
        FakeStore(type("Item", (), {"value": {"profile": "bad"}})()),
        FakeStore(error=OSError("fixture unavailable")),
    ],
)
async def test_repository_absent_or_invalid_store_data_has_a_fail_closed_contract(
    store: FakeStore,
) -> None:
    """A missing record is distinguishable; every malformed/unavailable Store result is not."""

    repository = PermissionProfileRepository(store)
    if store.item is None and store.error is None:
        assert await repository.get() is None
    else:
        with pytest.raises(PermissionProfileError) as error:
            await repository.get()
        assert error.value.category == "PERMISSION_PROFILE_UNAVAILABLE"


@pytest.mark.asyncio
async def test_public_sdk_adapter_requires_value_and_preserves_the_same_wire_record() -> None:
    """A changed public SDK response contract must fail before it reaches policy code."""

    client = FakeSDKClient({"value": _record().storage_value()})
    adapter = PublicPermissionProfileStoreAdapter(client)

    item = await adapter.aget(PROFILE_NAMESPACE, PROFILE_KEY)
    assert item is not None and item.value == _record().storage_value()
    await adapter.aput(PROFILE_NAMESPACE, PROFILE_KEY, _record().storage_value(), index=False)
    assert client.store.writes == [
        (PROFILE_NAMESPACE, PROFILE_KEY, _record().storage_value(), False)
    ]

    with pytest.raises(PermissionProfileError) as error:
        await PublicPermissionProfileStoreAdapter(FakeSDKClient({})).aget(
            PROFILE_NAMESPACE, PROFILE_KEY
        )
    assert error.value.category == "PERMISSION_PROFILE_UNAVAILABLE"
