from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, Protocol, TypeAlias
from uuid import UUID, uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    ValidationError,
    field_validator,
    model_validator,
)

SANDBOX_MAPPING_NAMESPACE = ("project-runtime", "sandboxes")
SANDBOX_SCHEMA_VERSION = 2
_LEGACY_SANDBOX_SCHEMA_VERSION = 1
_MUTABLE_STATES = frozenset(
    {"creating", "running", "interrupted", "recovery_required", "cleanup_required"}
)
_LOCKS: dict[str, asyncio.Lock] = {}
_SEARCH_PAGE_SIZE = 64
_MAX_MAPPING_RECORDS = 4096

SandboxNetworkMode = Literal["offline", "online"]
SandboxGenerationState = Literal[
    "creating",
    "running",
    "interrupted",
    "recovery_required",
    "cleanup_required",
    "killed",
]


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

    updated_at: datetime = Field(alias="updatedAt")

    @field_validator("updated_at")
    @classmethod
    def validate_updated_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() != timedelta(0):
            raise ValueError("updatedAt must be a timezone-aware UTC datetime")
        return value.astimezone(UTC)


class LegacySandboxGenerationRecord(_StrictSandboxRecord):
    """A schema-v1 mapping is visible only to an explicit migration/recovery owner."""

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
            "updatedAt": _utc_string(self.updated_at),
        }


class SandboxGenerationRecord(_StrictSandboxRecord):
    """A schema-v2 generation with a durable pre-create correlation identity."""

    schema_version: Literal[2] = Field(alias="schemaVersion")
    project_id: UUID = Field(alias="projectId")
    workspace_binding_version: int = Field(
        alias="workspaceBindingVersion", gt=0, strict=True
    )
    generation: int = Field(gt=0, strict=True)
    creation_correlation_id: UUID = Field(alias="creationCorrelationId")
    sandbox_id: SecretStr | None = Field(alias="sandboxId")
    network_mode: SandboxNetworkMode = Field(alias="networkMode")
    permission_profile_revision: int = Field(
        alias="permissionProfileRevision", gt=0, strict=True
    )
    state: SandboxGenerationState
    lease_id: UUID | None = Field(alias="leaseId")
    thread_id: UUID | None = Field(alias="threadId")

    @model_validator(mode="after")
    def validate_state(self) -> SandboxGenerationRecord:
        if self.state == "creating" and self.sandbox_id is not None:
            raise ValueError("creating mappings cannot have a sandboxId")
        if self.state in {"running", "cleanup_required"} and self.sandbox_id is None:
            raise ValueError(f"{self.state} mappings require a sandboxId")
        if self.state == "interrupted":
            if self.network_mode != "offline":
                raise ValueError("online mappings cannot be interrupted")
            if self.sandbox_id is None or self.lease_id is None or self.thread_id is None:
                raise ValueError("interrupted mappings require sandbox, lease and thread")
        return self

    def storage_value(self) -> dict[str, Any]:
        return {
            "schemaVersion": self.schema_version,
            "projectId": str(self.project_id),
            "workspaceBindingVersion": self.workspace_binding_version,
            "generation": self.generation,
            "creationCorrelationId": str(self.creation_correlation_id),
            "sandboxId": (
                None if self.sandbox_id is None else self.sandbox_id.get_secret_value()
            ),
            "networkMode": self.network_mode,
            "permissionProfileRevision": self.permission_profile_revision,
            "state": self.state,
            "leaseId": str(self.lease_id) if self.lease_id is not None else None,
            "threadId": str(self.thread_id) if self.thread_id is not None else None,
            "updatedAt": _utc_string(self.updated_at),
        }


SandboxMappingRecord: TypeAlias = SandboxGenerationRecord | LegacySandboxGenerationRecord


def _utc_string(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def sandbox_mapping_key(project_id: UUID) -> str:
    return str(project_id)


class SandboxStoreRepository:
    """Persist one opaque, compare-and-set E2B generation mapping per Project."""

    def __init__(
        self,
        store: SandboxStore | None,
        *,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._store = store
        self._now = now or (lambda: datetime.now(UTC))

    async def get(self, project_id: UUID) -> SandboxGenerationRecord | None:
        record = await self._get_mapping(project_id)
        if record is None:
            return None
        if isinstance(record, LegacySandboxGenerationRecord):
            raise SandboxRepositoryError("SANDBOX_LEGACY_MAPPING")
        return record

    async def get_for_recovery(self, project_id: UUID) -> SandboxMappingRecord | None:
        return await self._get_mapping(project_id)

    async def get_legacy_for_migration(
        self, project_id: UUID
    ) -> LegacySandboxGenerationRecord | None:
        record = await self._get_mapping(project_id)
        if record is None:
            return None
        if not isinstance(record, LegacySandboxGenerationRecord):
            raise SandboxRepositoryError("SANDBOX_MAPPING_NOT_LEGACY")
        return record

    async def list_records(self) -> tuple[SandboxGenerationRecord, ...]:
        records = await self._list_mappings()
        if any(isinstance(record, LegacySandboxGenerationRecord) for record in records):
            raise SandboxRepositoryError("SANDBOX_LEGACY_MAPPING")
        return tuple(
            record for record in records if isinstance(record, SandboxGenerationRecord)
        )

    async def list_for_recovery(self) -> tuple[SandboxMappingRecord, ...]:
        return await self._list_mappings()

    async def reserve_generation(
        self,
        *,
        project_id: UUID,
        workspace_binding_version: int,
        lease_id: UUID | None,
        thread_id: UUID | None,
        network_mode: SandboxNetworkMode,
        permission_profile_revision: int,
        expected: SandboxMappingRecord | None,
    ) -> SandboxGenerationRecord:
        async with self._lock(project_id):
            return await self._reserve_locked(
                project_id=project_id,
                workspace_binding_version=workspace_binding_version,
                lease_id=lease_id,
                thread_id=thread_id,
                network_mode=network_mode,
                permission_profile_revision=permission_profile_revision,
                expected=expected,
            )

    async def activate_generation(
        self, expected: SandboxGenerationRecord, *, sandbox_id: str
    ) -> SandboxGenerationRecord:
        async with self._lock(expected.project_id):
            current = await self._get_mapping(expected.project_id)
            if current != expected or expected.state not in {
                "creating",
                "recovery_required",
            }:
                raise SandboxMappingConflict()
            return await self._replace(expected, state="running", sandbox_id=sandbox_id)

    async def mark_recovery_required(
        self, expected: SandboxGenerationRecord
    ) -> SandboxGenerationRecord:
        return await self._mark_state(expected, "recovery_required")

    async def mark_cleanup_required(
        self, expected: SandboxGenerationRecord
    ) -> SandboxGenerationRecord:
        return await self._mark_state(expected, "cleanup_required")

    async def mark_killed(
        self, expected: SandboxGenerationRecord
    ) -> SandboxGenerationRecord:
        return await self._mark_state(expected, "killed")

    async def create_generation(
        self,
        *,
        project_id: UUID,
        workspace_binding_version: int,
        sandbox_id: str,
        lease_id: UUID | None,
        thread_id: UUID | None,
        expected: SandboxMappingRecord | None,
        permission_profile_revision: int = 1,
    ) -> SandboxGenerationRecord:
        """Phase-4 bridge; lifecycle callers move to reserve/create/activate in Task 4."""

        async with self._lock(project_id):
            reserved = await self._reserve_locked(
                project_id=project_id,
                workspace_binding_version=workspace_binding_version,
                lease_id=lease_id,
                thread_id=thread_id,
                network_mode="offline",
                permission_profile_revision=permission_profile_revision,
                expected=expected,
            )
            return await self._replace(reserved, state="running", sandbox_id=sandbox_id)

    async def transition(
        self,
        expected: SandboxGenerationRecord,
        *,
        state: SandboxGenerationState,
    ) -> SandboxGenerationRecord:
        """Compatibility transition for the existing offline recovery owner."""

        return await self._mark_state(expected, state)

    async def rebind_run(
        self, expected: SandboxGenerationRecord, *, lease_id: UUID
    ) -> SandboxGenerationRecord:
        """Rebind a running sandbox generation to a new run lease within the same thread."""

        async with self._lock(expected.project_id):
            current = await self._get_mapping(expected.project_id)
            if current != expected or expected.state != "running":
                raise SandboxMappingConflict()
            payload = expected.storage_value()
            payload["leaseId"] = str(lease_id)
            payload["updatedAt"] = _utc_string(self._now())
            replacement = SandboxGenerationRecord.model_validate(payload)
            await self._put(replacement)
            return replacement

    async def _mark_state(
        self, expected: SandboxGenerationRecord, state: SandboxGenerationState
    ) -> SandboxGenerationRecord:
        async with self._lock(expected.project_id):
            current = await self._get_mapping(expected.project_id)
            if current != expected or expected.state == "killed":
                raise SandboxMappingConflict()
            return await self._replace(expected, state=state)

    async def _reserve_locked(
        self,
        *,
        project_id: UUID,
        workspace_binding_version: int,
        lease_id: UUID | None,
        thread_id: UUID | None,
        network_mode: SandboxNetworkMode,
        permission_profile_revision: int,
        expected: SandboxMappingRecord | None,
    ) -> SandboxGenerationRecord:
        current = await self._get_mapping(project_id)
        if current != expected:
            raise SandboxMappingConflict()
        if current is not None and current.state in _MUTABLE_STATES:
            raise SandboxMappingConflict()
        record = SandboxGenerationRecord(
            schemaVersion=SANDBOX_SCHEMA_VERSION,
            projectId=project_id,
            workspaceBindingVersion=workspace_binding_version,
            generation=1 if current is None else current.generation + 1,
            creationCorrelationId=uuid4(),
            sandboxId=None,
            networkMode=network_mode,
            permissionProfileRevision=permission_profile_revision,
            state="creating",
            leaseId=lease_id,
            threadId=thread_id,
            updatedAt=self._now(),
        )
        await self._put(record)
        return record

    async def _replace(
        self,
        expected: SandboxGenerationRecord,
        *,
        state: SandboxGenerationState,
        sandbox_id: str | None = None,
    ) -> SandboxGenerationRecord:
        payload = expected.storage_value()
        payload["state"] = state
        payload["updatedAt"] = _utc_string(self._now())
        if sandbox_id is not None:
            payload["sandboxId"] = sandbox_id
        try:
            replacement = SandboxGenerationRecord.model_validate(payload)
        except ValidationError as error:
            raise SandboxRepositoryError("SANDBOX_MAPPING_TRANSITION_INVALID") from error
        await self._put(replacement)
        return replacement

    async def _get_mapping(self, project_id: UUID) -> SandboxMappingRecord | None:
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
        return self._parse_record(item.value, project_id)

    async def _list_mappings(self) -> tuple[SandboxMappingRecord, ...]:
        if self._store is None:
            raise SandboxRepositoryError("SANDBOX_STORE_UNAVAILABLE")
        records: list[SandboxMappingRecord] = []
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
                    value = item.value
                    project_id = UUID(str(value["projectId"]))
                except (AttributeError, KeyError, TypeError, ValueError) as error:
                    raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID") from error
                records.append(self._parse_record(value, project_id))
            if len(items) < _SEARCH_PAGE_SIZE:
                return tuple(records)
            offset += len(items)
        raise SandboxRepositoryError("SANDBOX_MAPPING_LIMIT_EXCEEDED")

    def _parse_record(
        self, value: Any, project_id: UUID
    ) -> SandboxMappingRecord:
        if not isinstance(value, Mapping):
            raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID")
        schema_version = value.get("schemaVersion")
        try:
            if schema_version == SANDBOX_SCHEMA_VERSION:
                record: SandboxMappingRecord = SandboxGenerationRecord.model_validate(value)
            elif schema_version == _LEGACY_SANDBOX_SCHEMA_VERSION:
                record = LegacySandboxGenerationRecord.model_validate(value)
            else:
                raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID")
        except SandboxRepositoryError:
            raise
        except ValidationError as error:
            raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID") from error
        if record.project_id != project_id:
            raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID")
        return record

    def _lock(self, project_id: UUID) -> asyncio.Lock:
        # Public SDK and ServerRuntime adapters can be distinct Python objects.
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
