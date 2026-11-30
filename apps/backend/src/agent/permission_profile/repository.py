from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from pydantic import ValidationError

from src.agent.permission_profile.types import (
    PROFILE_KEY,
    PROFILE_NAMESPACE,
    ApplicationPermissionProfile,
)


class PermissionProfileError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category


class PermissionProfileStore(Protocol):
    async def aget(self, namespace: tuple[str, ...], key: str) -> Any: ...

    async def aput(
        self,
        namespace: tuple[str, ...],
        key: str,
        value: dict[str, object],
        index: bool | list[str] | None = None,
    ) -> None: ...


class PublicStoreClient(Protocol):
    async def get_item(self, namespace: Sequence[str], key: str) -> Any: ...

    async def put_item(
        self,
        namespace: Sequence[str],
        key: str,
        value: Mapping[str, object],
        *,
        index: bool | list[str] | None = None,
    ) -> None: ...


class PublicPermissionProfileClient(Protocol):
    store: PublicStoreClient


@dataclass(frozen=True, slots=True)
class PermissionProfileStoreItem:
    value: object


class PublicPermissionProfileStoreAdapter:
    """Adapt the public async SDK Store surface to the repository port."""

    def __init__(self, client: PublicPermissionProfileClient) -> None:
        self._client = client

    async def aget(
        self, namespace: tuple[str, ...], key: str
    ) -> PermissionProfileStoreItem | None:
        try:
            item = await self._client.store.get_item(namespace, key)
        except Exception as error:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE") from error
        if item is None:
            return None
        if not isinstance(item, Mapping) or "value" not in item:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE")
        return PermissionProfileStoreItem(value=item["value"])

    async def aput(
        self,
        namespace: tuple[str, ...],
        key: str,
        value: dict[str, object],
        index: bool | list[str] | None = None,
    ) -> None:
        try:
            await self._client.store.put_item(namespace, key, value, index=index)
        except Exception as error:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE") from error


class PermissionProfileRepository:
    """Read/write the one strict global profile record through official Store APIs."""

    def __init__(self, store: PermissionProfileStore | None) -> None:
        self._store = store

    async def get(self) -> ApplicationPermissionProfile | None:
        if self._store is None:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE")
        try:
            item = await self._store.aget(PROFILE_NAMESPACE, PROFILE_KEY)
        except PermissionProfileError:
            raise
        except Exception as error:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE") from error
        if item is None:
            return None
        try:
            value = item.value
            return ApplicationPermissionProfile.model_validate(value)
        except (AttributeError, TypeError, ValidationError) as error:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE") from error

    async def put(self, record: ApplicationPermissionProfile) -> None:
        if self._store is None:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE")
        try:
            await self._store.aput(
                PROFILE_NAMESPACE,
                PROFILE_KEY,
                record.storage_value(),
                index=False,
            )
        except PermissionProfileError:
            raise
        except Exception as error:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE") from error
