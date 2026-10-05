from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, Protocol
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

SANDBOX_MAPPING_NAMESPACE = ("workspace-runtime", "sandboxes")
SANDBOX_SCHEMA_VERSION = 3
_MUTABLE_STATES = frozenset({"creating", "active", "idle", "disposing", "quarantined"})
_LOCKS: dict[str, asyncio.Lock] = {}
_SEARCH_PAGE_SIZE = 64
_MAX_MAPPING_RECORDS = 4096
_CLEANUP_RETRY_BASE_SECONDS = 15
_CLEANUP_RETRY_MAX_SECONDS = 900

SandboxNetworkMode = Literal["offline", "online"]

SandboxGenerationState = Literal[
    "creating", "active", "idle", "disposing", "disposed", "quarantined"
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
    key: str | None = None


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
        return _StoreItem(value=item["value"], key=key)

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
            if (
                not isinstance(item, Mapping)
                or "value" not in item
                or not isinstance(item.get("key"), str)
            ):
                raise SandboxRepositoryError("SANDBOX_STORE_CONTRACT_INVALID")
            result.append(_StoreItem(value=item["value"], key=item["key"]))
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


class SandboxGenerationRecord(_StrictSandboxRecord):
    """A v3 sandbox generation owned by exactly one Workspace conversation."""

    schema_version: Literal[3] = Field(alias="schemaVersion")
    workspace_id: UUID = Field(alias="workspaceId")
    thread_id: UUID = Field(alias="threadId")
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
    template_id: str = Field(alias="templateId", min_length=1, max_length=128)
    template_fingerprint: str = Field(
        alias="templateFingerprint", pattern=r"^[0-9a-f]{64}$"
    )
    last_activity_at: datetime = Field(alias="lastActivityAt")
    state: SandboxGenerationState
    lease_id: UUID | None = Field(alias="leaseId")
    cleanup_attempts: int = Field(default=0, alias="cleanupAttempts", ge=0, strict=True)
    retry_after: datetime | None = Field(default=None, alias="retryAfter")

    @field_validator("last_activity_at")
    @classmethod
    def validate_last_activity_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() != timedelta(0):
            raise ValueError("lastActivityAt must be a timezone-aware UTC datetime")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def validate_state(self) -> SandboxGenerationRecord:
        if self.state == "creating" and self.sandbox_id is not None:
            raise ValueError("creating mappings cannot have a sandboxId")
        if self.state in {"active", "idle", "disposing"} and self.sandbox_id is None:
            raise ValueError(f"{self.state} mappings require a sandboxId")
        if self.state == "disposed" and self.sandbox_id is not None:
            raise ValueError("disposed mappings cannot retain a sandboxId")
        if self.state in {"creating", "active"} and self.lease_id is None:
            raise ValueError(f"{self.state} mappings require a leaseId")
        if self.retry_after is not None and (
            self.retry_after.tzinfo is None
            or self.retry_after.utcoffset() != timedelta(0)
        ):
            raise ValueError("retryAfter must be a timezone-aware UTC datetime")
        return self

    def storage_value(self) -> dict[str, Any]:
        return {
            "schemaVersion": self.schema_version,
            "workspaceId": str(self.workspace_id),
            "threadId": str(self.thread_id),
            "workspaceBindingVersion": self.workspace_binding_version,
            "generation": self.generation,
            "creationCorrelationId": str(self.creation_correlation_id),
            "sandboxId": (
                None if self.sandbox_id is None else self.sandbox_id.get_secret_value()
            ),
            "networkMode": self.network_mode,
            "permissionProfileRevision": self.permission_profile_revision,
            "templateId": self.template_id,
            "templateFingerprint": self.template_fingerprint,
            "lastActivityAt": _utc_string(self.last_activity_at),
            "state": self.state,
            "leaseId": str(self.lease_id) if self.lease_id is not None else None,
            "cleanupAttempts": self.cleanup_attempts,
            "retryAfter": (
                None if self.retry_after is None else _utc_string(self.retry_after)
            ),
            "updatedAt": _utc_string(self.updated_at),
        }


def _utc_string(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def sandbox_mapping_key(workspace_id: UUID, thread_id: UUID) -> str:
    return f"v3:{workspace_id}:{thread_id}"


class SandboxStoreRepository:
    """Persist compare-and-set E2B generations for exact Workspace conversations."""

    def __init__(
        self,
        store: SandboxStore | None,
        *,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._store = store
        self._now = now or (lambda: datetime.now(UTC))

    async def get(
        self, workspace_id: UUID, thread_id: UUID
    ) -> SandboxGenerationRecord | None:
        """Read only the v3 mapping for this exact immutable conversation."""

        record = await self._get_by_key(sandbox_mapping_key(workspace_id, thread_id))
        if record is None:
            return None
        if record.workspace_id != workspace_id or record.thread_id != thread_id:
            raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID")
        return record

    async def get_for_recovery(
        self, workspace_id: UUID, thread_id: UUID
    ) -> SandboxGenerationRecord | None:
        return await self.get(workspace_id, thread_id)

    async def list_records(self) -> tuple[SandboxGenerationRecord, ...]:
        return await self._list_mappings()

    async def list_for_recovery(self) -> tuple[SandboxGenerationRecord, ...]:
        return await self._list_mappings()

    async def reserve_generation(
        self,
        *,
        workspace_id: UUID,
        workspace_binding_version: int,
        lease_id: UUID | None,
        thread_id: UUID | None,
        network_mode: SandboxNetworkMode,
        permission_profile_revision: int,
        expected: SandboxGenerationRecord | None,
        template_id: str,
        template_fingerprint: str,
    ) -> SandboxGenerationRecord:
        if thread_id is None:
            raise SandboxRepositoryError("SANDBOX_THREAD_REQUIRED")
        async with self._lock(workspace_id, thread_id):
            return await self._reserve_locked(
                workspace_id=workspace_id,
                workspace_binding_version=workspace_binding_version,
                lease_id=lease_id,
                thread_id=thread_id,
                network_mode=network_mode,
                permission_profile_revision=permission_profile_revision,
                template_id=template_id,
                template_fingerprint=template_fingerprint,
                expected=expected,
            )

    async def activate_generation(
        self, expected: SandboxGenerationRecord, *, sandbox_id: str
    ) -> SandboxGenerationRecord:
        async with self._lock(expected.workspace_id, expected.thread_id):
            current = await self.get(expected.workspace_id, expected.thread_id)
            if current != expected or expected.state != "creating":
                raise SandboxMappingConflict()
            return await self._replace(expected, state="active", sandbox_id=sandbox_id)

    async def mark_recovery_required(
        self, expected: SandboxGenerationRecord
    ) -> SandboxGenerationRecord:
        return await self._mark_state(expected, "quarantined")

    async def mark_cleanup_required(
        self, expected: SandboxGenerationRecord
    ) -> SandboxGenerationRecord:
        return await self._mark_state(expected, "disposing")

    async def mark_killed(
        self, expected: SandboxGenerationRecord
    ) -> SandboxGenerationRecord:
        return await self._mark_state(
            expected, "disposed", clear_sandbox_id=True, clear_lease_id=True
        )

    async def resolve_quarantined_creation(
        self, expected: SandboxGenerationRecord, *, sandbox_id: str
    ) -> SandboxGenerationRecord:
        """Persist an exact discovered provider ID before retrying its disposal."""
        async with self._lock(expected.workspace_id, expected.thread_id):
            current = await self.get(expected.workspace_id, expected.thread_id)
            if (
                current != expected
                or expected.state != "quarantined"
                or expected.sandbox_id is not None
            ):
                raise SandboxMappingConflict()
            payload = expected.storage_value()
            payload["sandboxId"] = sandbox_id
            payload["state"] = "disposing"
            payload["cleanupAttempts"] = 0
            payload["retryAfter"] = _utc_string(self._now())
            payload["updatedAt"] = _utc_string(self._now())
            try:
                replacement = SandboxGenerationRecord.model_validate(payload)
            except ValidationError as error:
                raise SandboxRepositoryError(
                    "SANDBOX_MAPPING_TRANSITION_INVALID"
                ) from error
            await self._put(replacement)
            return replacement

    async def mark_idle(
        self,
        expected: SandboxGenerationRecord,
        *,
        keep_lease: bool = False,
    ) -> SandboxGenerationRecord:
        return await self._mark_state(expected, "idle", clear_lease_id=not keep_lease)

    async def schedule_cleanup_retry(
        self, expected: SandboxGenerationRecord
    ) -> SandboxGenerationRecord:
        """Persist bounded exponential retry timing for one exact disposing generation."""

        async with self._lock(expected.workspace_id, expected.thread_id):
            current = await self.get(expected.workspace_id, expected.thread_id)
            if current != expected or expected.state not in {
                "disposing",
                "quarantined",
            }:
                raise SandboxMappingConflict()
            attempts = expected.cleanup_attempts + 1
            delay = min(
                _CLEANUP_RETRY_MAX_SECONDS,
                _CLEANUP_RETRY_BASE_SECONDS * (2 ** min(expected.cleanup_attempts, 6)),
            )
            payload = expected.storage_value()
            payload["cleanupAttempts"] = attempts
            payload["retryAfter"] = _utc_string(self._now() + timedelta(seconds=delay))
            payload["updatedAt"] = _utc_string(self._now())
            try:
                replacement = SandboxGenerationRecord.model_validate(payload)
            except ValidationError as error:
                raise SandboxRepositoryError(
                    "SANDBOX_MAPPING_TRANSITION_INVALID"
                ) from error
            await self._put(replacement)
            return replacement

    async def rebind_run(
        self, expected: SandboxGenerationRecord, *, lease_id: UUID
    ) -> SandboxGenerationRecord:
        """Rebind a running sandbox generation to a new run lease within the same thread."""

        async with self._lock(expected.workspace_id, expected.thread_id):
            current = await self.get(expected.workspace_id, expected.thread_id)
            if current != expected or expected.state not in {"active", "idle"}:
                raise SandboxMappingConflict()
            payload = expected.storage_value()
            payload["leaseId"] = str(lease_id)
            payload["state"] = "active"
            payload["lastActivityAt"] = _utc_string(self._now())
            payload["updatedAt"] = _utc_string(self._now())
            replacement = SandboxGenerationRecord.model_validate(payload)
            await self._put(replacement)
            return replacement

    async def _mark_state(
        self,
        expected: SandboxGenerationRecord,
        state: SandboxGenerationState,
        *,
        clear_sandbox_id: bool = False,
        clear_lease_id: bool = False,
    ) -> SandboxGenerationRecord:
        async with self._lock(expected.workspace_id, expected.thread_id):
            current = await self.get(expected.workspace_id, expected.thread_id)
            if current != expected:
                raise SandboxMappingConflict()
            return await self._replace(
                expected,
                state=state,
                clear_sandbox_id=clear_sandbox_id,
                clear_lease_id=clear_lease_id,
            )

    async def _reserve_locked(
        self,
        *,
        workspace_id: UUID,
        workspace_binding_version: int,
        lease_id: UUID | None,
        thread_id: UUID | None,
        network_mode: SandboxNetworkMode,
        permission_profile_revision: int,
        template_id: str,
        template_fingerprint: str,
        expected: SandboxGenerationRecord | None,
    ) -> SandboxGenerationRecord:
        if thread_id is None:
            raise SandboxRepositoryError("SANDBOX_THREAD_REQUIRED")
        current = await self.get(workspace_id, thread_id)
        if current != expected:
            raise SandboxMappingConflict()
        if current is not None and current.state in _MUTABLE_STATES:
            raise SandboxMappingConflict()
        if current is not None and (
            current.thread_id != thread_id or current.workspace_id != workspace_id
        ):
            raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID")
        record = SandboxGenerationRecord(
            schemaVersion=SANDBOX_SCHEMA_VERSION,
            workspaceId=workspace_id,
            threadId=thread_id,
            workspaceBindingVersion=workspace_binding_version,
            generation=1 if current is None else current.generation + 1,
            creationCorrelationId=uuid4(),
            sandboxId=None,
            networkMode=network_mode,
            permissionProfileRevision=permission_profile_revision,
            templateId=template_id,
            templateFingerprint=template_fingerprint,
            lastActivityAt=self._now(),
            state="creating",
            leaseId=lease_id,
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
        clear_sandbox_id: bool = False,
        clear_lease_id: bool = False,
    ) -> SandboxGenerationRecord:
        allowed = {
            "creating": {"active", "disposed", "quarantined"},
            "active": {"active", "idle", "disposing", "quarantined"},
            "idle": {"active", "disposing", "quarantined"},
            "disposing": {"disposed", "quarantined"},
            "quarantined": {"disposing", "disposed"},
            "disposed": set(),
        }
        if state not in allowed[expected.state]:
            raise SandboxRepositoryError("SANDBOX_MAPPING_TRANSITION_INVALID")
        payload = expected.storage_value()
        payload["state"] = state
        payload["lastActivityAt"] = _utc_string(self._now())
        payload["updatedAt"] = _utc_string(self._now())
        if sandbox_id is not None:
            payload["sandboxId"] = sandbox_id
        elif clear_sandbox_id:
            payload["sandboxId"] = None
        if clear_lease_id:
            payload["leaseId"] = None
        if state == "disposing" and expected.state != "disposing":
            payload["cleanupAttempts"] = 0
            payload["retryAfter"] = _utc_string(self._now())
        elif state in {"idle", "disposed"}:
            payload["cleanupAttempts"] = 0
            payload["retryAfter"] = None
        try:
            replacement = SandboxGenerationRecord.model_validate(payload)
        except ValidationError as error:
            raise SandboxRepositoryError(
                "SANDBOX_MAPPING_TRANSITION_INVALID"
            ) from error
        await self._put(replacement)
        return replacement

    async def _get_by_key(self, key: str) -> SandboxGenerationRecord | None:
        if self._store is None:
            raise SandboxRepositoryError("SANDBOX_STORE_UNAVAILABLE")
        try:
            item = await self._store.aget(SANDBOX_MAPPING_NAMESPACE, key)
        except SandboxRepositoryError:
            raise
        except Exception as error:
            raise SandboxRepositoryError("SANDBOX_STORE_UNAVAILABLE") from error
        if item is None:
            return None
        record = self._parse_record(item.value, key)
        item_key = getattr(item, "key", None)
        if item_key is not None and item_key != key:
            raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID")
        return record

    async def _list_mappings(self) -> tuple[SandboxGenerationRecord, ...]:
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
                    value = item.value
                    item_key = item.key
                except AttributeError as error:
                    raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID") from error
                if not isinstance(item_key, str):
                    raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID")
                records.append(self._parse_record(value, item_key))
            if len(items) < _SEARCH_PAGE_SIZE:
                return tuple(records)
            offset += len(items)
        raise SandboxRepositoryError("SANDBOX_MAPPING_LIMIT_EXCEEDED")

    def _parse_record(self, value: Any, key: str) -> SandboxGenerationRecord:
        try:
            record = SandboxGenerationRecord.model_validate(value)
        except ValidationError as error:
            raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID") from error
        if key != sandbox_mapping_key(record.workspace_id, record.thread_id):
            raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID")
        return record

    def _lock(self, workspace_id: UUID, thread_id: UUID) -> asyncio.Lock:
        # Public SDK and ServerRuntime adapters can be distinct Python objects.
        return _LOCKS.setdefault(
            sandbox_mapping_key(workspace_id, thread_id), asyncio.Lock()
        )

    async def _put(self, record: SandboxGenerationRecord) -> None:
        if self._store is None:
            raise SandboxRepositoryError("SANDBOX_STORE_UNAVAILABLE")
        try:
            await self._store.aput(
                SANDBOX_MAPPING_NAMESPACE,
                sandbox_mapping_key(record.workspace_id, record.thread_id),
                record.storage_value(),
                index=False,
            )
        except Exception as error:
            raise SandboxRepositoryError("SANDBOX_STORE_UNAVAILABLE") from error
