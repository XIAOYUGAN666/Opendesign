from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol, TypeVar
from uuid import UUID

from pydantic import BaseModel, ValidationError

from src.agent.permission_profile.rules import WORKSPACE_RULES_NAMESPACE, WorkspacePermissionRules
from src.agent.permission_profile.types import (
    PROFILE_KEY,
    PROFILE_NAMESPACE,
    RUN_PERMISSION_NAMESPACE,
    THREAD_PROFILE_NAMESPACE,
    ApplicationPermissionProfile,
    ThreadPermissionSelection,
)
from src.agent.runtime.run_context import RunPermissionSnapshot

_Record = TypeVar("_Record", bound=BaseModel)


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
    async def get_item(self, namespace: Sequence[str], /, key: str) -> Any: ...

    async def put_item(
        self,
        namespace: Sequence[str],
        /,
        key: str,
        value: Mapping[str, object],
        *,
        index: Literal[False] | list[str] | None = None,
    ) -> None: ...


class PublicPermissionProfileClient(Protocol):
    @property
    def store(self) -> PublicStoreClient: ...


@dataclass(frozen=True, slots=True)
class PermissionProfileStoreItem:
    value: object


class PublicPermissionProfileStoreAdapter:
    """Adapt the public async SDK Store surface to the repository port."""

    def __init__(self, client: PublicPermissionProfileClient) -> None:
        self._client = client

    async def aget(self, namespace: tuple[str, ...], key: str) -> PermissionProfileStoreItem | None:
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
        if index is True:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE")
        try:
            await self._client.store.put_item(namespace, key, value, index=index)
        except Exception as error:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE") from error


class PermissionProfileRepository:
    """Read/write settings and frozen snapshots through the official Store API."""

    def __init__(self, store: PermissionProfileStore | None) -> None:
        self._store = store

    async def get(self) -> ApplicationPermissionProfile | None:
        return await self._get(PROFILE_NAMESPACE, PROFILE_KEY, ApplicationPermissionProfile)

    async def put(self, record: ApplicationPermissionProfile) -> None:
        await self._put(PROFILE_NAMESPACE, PROFILE_KEY, record.storage_value())

    async def get_thread(self, thread_id: UUID) -> ThreadPermissionSelection | None:
        selection = await self._get(
            THREAD_PROFILE_NAMESPACE, str(thread_id), ThreadPermissionSelection
        )
        if selection is not None and selection.revision == 0:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE")
        return selection

    async def put_thread(self, thread_id: UUID, record: ThreadPermissionSelection) -> None:
        await self._put(THREAD_PROFILE_NAMESPACE, str(thread_id), record.storage_value())

    async def get_rules(self, workspace_id: UUID) -> WorkspacePermissionRules | None:
        snapshot = await self._get(WORKSPACE_RULES_NAMESPACE, str(workspace_id), WorkspacePermissionRules)
        if snapshot is not None and snapshot.workspace_id != workspace_id:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE")
        return snapshot

    async def put_rules(self, snapshot: WorkspacePermissionRules) -> None:
        await self._put(
            WORKSPACE_RULES_NAMESPACE,
            str(snapshot.workspace_id),
            snapshot.model_dump(mode="json", by_alias=True),
        )

    async def get_run(self, thread_id: UUID, run_id: UUID) -> RunPermissionSnapshot | None:
        snapshot = await self._get(
            (*RUN_PERMISSION_NAMESPACE, str(thread_id)), str(run_id), RunPermissionSnapshot
        )
        if snapshot is not None and (
            snapshot.thread_id != thread_id or snapshot.logical_run_id != run_id
        ):
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE")
        return snapshot

    async def put_run(self, snapshot: RunPermissionSnapshot) -> None:
        await self._put(
            (*RUN_PERMISSION_NAMESPACE, str(snapshot.thread_id)),
            str(snapshot.logical_run_id),
            snapshot.model_dump(mode="json", by_alias=True),
        )

    async def _get(
        self, namespace: tuple[str, ...], key: str, model: type[_Record]
    ) -> _Record | None:
        if self._store is None:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE")
        try:
            item = await self._store.aget(namespace, key)
        except PermissionProfileError:
            raise
        except Exception as error:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE") from error
        if item is None:
            return None
        try:
            value = item.value
            return model.model_validate(value)
        except (AttributeError, TypeError, ValidationError) as error:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE") from error

    async def _put(self, namespace: tuple[str, ...], key: str, value: dict[str, object]) -> None:
        if self._store is None:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE")
        try:
            await self._store.aput(
                namespace,
                key,
                value,
                index=False,
            )
        except PermissionProfileError:
            raise
        except Exception as error:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE") from error
