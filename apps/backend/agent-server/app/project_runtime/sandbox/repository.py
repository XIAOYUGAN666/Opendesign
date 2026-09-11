from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError

SANDBOX_MAPPING_NAMESPACE = ("project-runtime", "sandboxes")
SANDBOX_SCHEMA_VERSION = 1
_MUTABLE_STATES = frozenset({"creating", "running", "interrupted", "cleanup_required"})
_LOCKS: dict[str, asyncio.Lock] = {}
_SEARCH_PAGE_SIZE = 64
_MAX_MAPPING_RECORDS = 4096


class SandboxStore(Protocol):
    async def aget(self, namespace: tuple[str, ...], key: str) -> Any: ...

    async def aput(
        self,
        namespace: tuple[str, ...],
        key: str,
        value: dict[str, Any],
        index: bool | list[str] | None = None,
    ) -> None: ...

    async def asearch(
        self,
        namespace_prefix: tuple[str, ...],
        /,
        *,
        limit: int,
        offset: int,
    ) -> Sequence[Any]: ...


class PublicStoreClient(Protocol):
    async def get_item(self, namespace: Sequence[str], key: str) -> Any: ...

    async def put_item(
        self,
        namespace: Sequence[str],
        key: str,
        value: Mapping[str, Any],
        *,
        index: bool | list[str] | None = None,
    ) -> None: ...

    async def search_items(
        self,
        namespace_prefix: Sequence[str],
        /,
        *,
        limit: int,
        offset: int,
    ) -> Any: ...


@dataclass(frozen=True, slots=True)
class _StoreItem:
    value: Any


class PublicSandboxStoreAdapter:
    """Adapt the official async LangGraph SDK Store client to BaseStore shape."""

    def __init__(self, client: PublicStoreClient) -> None:
        self._client = client

    async def aget(self, namespace: tuple[str, ...], key: str) -> _StoreItem | None:
        item = await self._client.get_item(namespace, key)
        if item is None:
            return None
        if not isinstance(item, Mapping) or "value" not in item:
            raise SandboxRepositoryError("SANDBOX_STORE_CONTRACT_INVALID")
        return _StoreItem(value=item["value"])

    async def aput(
        self,
        namespace: tuple[str, ...],
        key: str,
        value: dict[str, Any],
        index: bool | list[str] | None = None,
    ) -> None:
        await self._client.put_item(namespace, key, value, index=index)

    async def asearch(
        self,
        namespace_prefix: tuple[str, ...],
        /,
        *,
        limit: int,
        offset: int,
    ) -> Sequence[_StoreItem]:
        response = await self._client.search_items(
            namespace_prefix, limit=limit, offset=offset
        )
        if not isinstance(response, Mapping) or not isinstance(
            response.get("items"), list
        ):
            raise SandboxRepositoryError("SANDBOX_STORE_CONTRACT_INVALID")
        result: list[_StoreItem] = []
        for item in response["items"]:
            if not isinstance(item, Mapping) or "value" not in item:
                raise SandboxRepositoryError("SANDBOX_STORE_CONTRACT_INVALID")
            result.append(_StoreItem(value=item["value"]))
        return result


class SandboxRepositoryError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category


class SandboxMappingConflict(SandboxRepositoryError):
    def __init__(self) -> None:
        super().__init__("SANDBOX_MAPPING_CONFLICT")


class _StrictSandboxRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class SandboxGenerationRecord(_StrictSandboxRecord):
    schema_version: Literal[1] = Field(alias="schemaVersion")
    project_id: UUID = Field(alias="projectId")
    workspace_binding_version: int = Field(
        alias="workspaceBindingVersion", gt=0, strict=True
    )
    generation: int = Field(gt=0, strict=True)
    sandbox_id: SecretStr = Field(alias="sandboxId")
    network_mode: Literal["offline"] = Field(alias="networkMode")
    state: Literal["creating", "running", "interrupted", "cleanup_required", "killed"]
    lease_id: UUID | None = Field(alias="leaseId")
    thread_id: UUID | None = Field(alias="threadId")
    updated_at: datetime = Field(alias="updatedAt")

    def storage_value(self) -> dict[str, Any]:
        return {
            "schemaVersion": self.schema_version,
            "projectId": str(self.project_id),
            "workspaceBindingVersion": self.workspace_binding_version,
            "generation": self.generation,
            "sandboxId": self.sandbox_id.get_secret_value(),
            "networkMode": self.network_mode,
            "state": self.state,
            "leaseId": str(self.lease_id) if self.lease_id is not None else None,
            "threadId": str(self.thread_id) if self.thread_id is not None else None,
            "updatedAt": self.updated_at.isoformat(),
        }


def sandbox_mapping_key(project_id: UUID) -> str:
    return str(project_id)


class SandboxStoreRepository:
    """Persist one opaque E2B generation mapping per Project.

    The locked public Store contract exposes get/put but no storage-level
    conditional put. Mutations therefore perform an exact read/compare/write
    under a process-local key lock. This prevents stale lifecycle work in the
    Agent Server process from replacing or clearing a newer generation; callers
    must still treat an unavailable Store as fail-closed.
    """

    def __init__(
        self,
        store: SandboxStore | None,
        *,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._store = store
        self._now = now or (lambda: datetime.now(UTC))

    async def get(self, project_id: UUID) -> SandboxGenerationRecord | None:
        if self._store is None:
            raise SandboxRepositoryError("SANDBOX_STORE_UNAVAILABLE")
        try:
            item = await self._store.aget(
                SANDBOX_MAPPING_NAMESPACE, sandbox_mapping_key(project_id)
            )
        except SandboxRepositoryError:
            raise
        except Exception as error:
            raise SandboxRepositoryError("SANDBOX_STORE_UNAVAILABLE") from error
        if item is None:
            return None
        try:
            record = SandboxGenerationRecord.model_validate(item.value)
        except ValidationError as error:
            raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID") from error
        if record.project_id != project_id:
            raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID")
        return record

    async def list_records(self) -> tuple[SandboxGenerationRecord, ...]:
        if self._store is None:
            raise SandboxRepositoryError("SANDBOX_STORE_UNAVAILABLE")
        records: list[SandboxGenerationRecord] = []
        offset = 0
        while offset < _MAX_MAPPING_RECORDS:
            try:
                items = await self._store.asearch(
                    SANDBOX_MAPPING_NAMESPACE,
                    limit=_SEARCH_PAGE_SIZE,
                    offset=offset,
                )
            except SandboxRepositoryError:
                raise
            except Exception as error:
                raise SandboxRepositoryError("SANDBOX_STORE_UNAVAILABLE") from error
            for item in items:
                try:
                    record = SandboxGenerationRecord.model_validate(item.value)
                except (AttributeError, ValidationError) as error:
                    raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID") from error
                records.append(record)
            if len(items) < _SEARCH_PAGE_SIZE:
                return tuple(records)
            offset += len(items)
        raise SandboxRepositoryError("SANDBOX_MAPPING_LIMIT_EXCEEDED")

    async def create_generation(
        self,
        *,
        project_id: UUID,
        workspace_binding_version: int,
        sandbox_id: str,
        lease_id: UUID | None,
        thread_id: UUID | None,
        expected: SandboxGenerationRecord | None,
    ) -> SandboxGenerationRecord:
        async with self._lock(project_id):
            current = await self.get(project_id)
            if current != expected:
                raise SandboxMappingConflict()
            if current is not None and current.state in _MUTABLE_STATES:
                raise SandboxMappingConflict()
            record = SandboxGenerationRecord(
                schemaVersion=SANDBOX_SCHEMA_VERSION,
                projectId=project_id,
                workspaceBindingVersion=workspace_binding_version,
                generation=1 if current is None else current.generation + 1,
                sandboxId=sandbox_id,
                networkMode="offline",
                state="running",
                leaseId=lease_id,
                threadId=thread_id,
                updatedAt=self._now(),
            )
            await self._put(record)
            return record

    async def transition(
        self,
        expected: SandboxGenerationRecord,
        *,
        state: Literal[
            "creating", "running", "interrupted", "cleanup_required", "killed"
        ],
    ) -> SandboxGenerationRecord:
        async with self._lock(expected.project_id):
            current = await self.get(expected.project_id)
            if current != expected:
                raise SandboxMappingConflict()
            replacement = expected.model_copy(
                update={"state": state, "updated_at": self._now()}
            )
            await self._put(replacement)
            return replacement

    def _lock(self, project_id: UUID) -> asyncio.Lock:
        # The public SDK adapter and ServerRuntime.store reach the same local
        # Store through different Python objects.  A project-keyed process lock
        # keeps their read/compare/write critical sections shared.
        return _LOCKS.setdefault(sandbox_mapping_key(project_id), asyncio.Lock())

    async def _put(self, record: SandboxGenerationRecord) -> None:
        if self._store is None:
            raise SandboxRepositoryError("SANDBOX_STORE_UNAVAILABLE")
        try:
            await self._store.aput(
                SANDBOX_MAPPING_NAMESPACE,
                sandbox_mapping_key(record.project_id),
                record.storage_value(),
                index=False,
            )
        except Exception as error:
            raise SandboxRepositoryError("SANDBOX_STORE_UNAVAILABLE") from error
