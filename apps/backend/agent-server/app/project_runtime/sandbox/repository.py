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
SANDBOX_SCHEMA_VERSION = 3
_LEGACY_V1_SCHEMA_VERSION = 1
_LEGACY_V2_SCHEMA_VERSION = 2
_MUTABLE_STATES = frozenset({"creating", "active", "idle", "disposing", "quarantined"})
_LOCKS: dict[str, asyncio.Lock] = {}
_SEARCH_PAGE_SIZE = 64
_MAX_MAPPING_RECORDS = 4096
_CLEANUP_RETRY_BASE_SECONDS = 15
_CLEANUP_RETRY_MAX_SECONDS = 900
_LEGACY_CLEANUP_RETRY_SECONDS = 30

SandboxNetworkMode = Literal["offline", "online"]
LegacySandboxGenerationState = Literal[
    "creating",
    "running",
    "interrupted",
    "recovery_required",
    "cleanup_required",
    "killed",
]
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


class LegacyProjectSandboxGenerationRecord(_StrictSandboxRecord):
    """A schema-v2 Project-keyed record available only to the legacy reconciler."""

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
    state: Literal[
        "creating",
        "running",
        "interrupted",
        "recovery_required",
        "cleanup_required",
        "killed",
    ]
    lease_id: UUID | None = Field(alias="leaseId")
    thread_id: UUID | None = Field(alias="threadId")

    @model_validator(mode="after")
    def validate_state(self) -> LegacyProjectSandboxGenerationRecord:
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


class SandboxGenerationRecord(_StrictSandboxRecord):
    """A v3 sandbox generation owned by exactly one Project conversation."""

    schema_version: Literal[3] = Field(alias="schemaVersion")
    project_id: UUID = Field(alias="projectId")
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
    template_fingerprint: str = Field(alias="templateFingerprint", pattern=r"^[0-9a-f]{64}$")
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
            "projectId": str(self.project_id),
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


SandboxMappingRecord: TypeAlias = (
    SandboxGenerationRecord
    | LegacyProjectSandboxGenerationRecord
    | LegacySandboxGenerationRecord
)


def _utc_string(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def sandbox_mapping_key(project_id: UUID, thread_id: UUID) -> str:
    return f"v3:{project_id}:{thread_id}"


def legacy_sandbox_mapping_key(project_id: UUID) -> str:
    return str(project_id)


class SandboxStoreRepository:
    """Persist compare-and-set E2B generations for exact Project conversations."""

    def __init__(
        self,
        store: SandboxStore | None,
        *,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._store = store
        self._now = now or (lambda: datetime.now(UTC))

    async def get(
        self, project_id: UUID, thread_id: UUID
    ) -> SandboxGenerationRecord | None:
        """Read only the v3 mapping for this exact immutable conversation."""

        record = await self._get_by_key(sandbox_mapping_key(project_id, thread_id))
        if record is None:
            return None
        if not isinstance(record, SandboxGenerationRecord):
            raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID")
        if record.project_id != project_id or record.thread_id != thread_id:
            raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID")
        return record

    async def get_for_recovery(
        self, project_id: UUID, thread_id: UUID
    ) -> SandboxGenerationRecord | None:
        return await self.get(project_id, thread_id)

    async def get_legacy_for_migration(
        self, project_id: UUID
    ) -> LegacyProjectSandboxGenerationRecord | LegacySandboxGenerationRecord | None:
        record = await self._get_by_key(legacy_sandbox_mapping_key(project_id))
        if record is None:
            return None
        if not isinstance(
            record, (LegacyProjectSandboxGenerationRecord, LegacySandboxGenerationRecord)
        ):
            raise SandboxRepositoryError("SANDBOX_MAPPING_NOT_LEGACY")
        return record

    async def list_records(self) -> tuple[SandboxGenerationRecord, ...]:
        records = await self._list_mappings()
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
        expected: SandboxGenerationRecord | None,
        template_id: str,
        template_fingerprint: str,
    ) -> SandboxGenerationRecord:
        if thread_id is None:
            raise SandboxRepositoryError("SANDBOX_THREAD_REQUIRED")
        async with self._lock(project_id, thread_id):
            return await self._reserve_locked(
                project_id=project_id,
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
        async with self._lock(expected.project_id, expected.thread_id):
            current = await self.get(expected.project_id, expected.thread_id)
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

    async def mark_legacy_cleanup_required(
        self,
        expected: LegacyProjectSandboxGenerationRecord,
        *,
        sandbox_id: str | None = None,
    ) -> LegacyProjectSandboxGenerationRecord:
        async with self._legacy_lock(expected.project_id):
            current = await self.get_legacy_for_migration(expected.project_id)
            if current != expected:
                raise SandboxMappingConflict()
            payload = expected.storage_value()
            if sandbox_id is not None:
                payload["sandboxId"] = sandbox_id
            payload["state"] = "cleanup_required"
            payload["updatedAt"] = _utc_string(self._now())
            try:
                replacement = LegacyProjectSandboxGenerationRecord.model_validate(payload)
            except ValidationError as error:
                raise SandboxRepositoryError("SANDBOX_MAPPING_TRANSITION_INVALID") from error
            await self._put_legacy(replacement)
            return replacement

    async def mark_legacy_killed(
        self, expected: LegacyProjectSandboxGenerationRecord
    ) -> LegacyProjectSandboxGenerationRecord:
        async with self._legacy_lock(expected.project_id):
            current = await self.get_legacy_for_migration(expected.project_id)
            if current != expected or expected.state not in {"creating", "cleanup_required"}:
                raise SandboxMappingConflict()
            payload = expected.storage_value()
            payload["sandboxId"] = None
            payload["leaseId"] = None
            payload["state"] = "killed"
            payload["updatedAt"] = _utc_string(self._now())
            try:
                replacement = LegacyProjectSandboxGenerationRecord.model_validate(payload)
            except ValidationError as error:
                raise SandboxRepositoryError("SANDBOX_MAPPING_TRANSITION_INVALID") from error
            await self._put_legacy(replacement)
            return replacement

    async def resolve_quarantined_creation(
        self, expected: SandboxGenerationRecord, *, sandbox_id: str
    ) -> SandboxGenerationRecord:
        """Persist an exact discovered provider ID before retrying its disposal."""
        async with self._lock(expected.project_id, expected.thread_id):
            current = await self.get(expected.project_id, expected.thread_id)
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
                raise SandboxRepositoryError("SANDBOX_MAPPING_TRANSITION_INVALID") from error
            await self._put(replacement)
            return replacement

    async def mark_idle(
        self,
        expected: SandboxGenerationRecord,
        *,
        keep_lease: bool = False,
    ) -> SandboxGenerationRecord:
        return await self._mark_state(
            expected, "idle", clear_lease_id=not keep_lease
        )

    async def schedule_cleanup_retry(
        self, expected: SandboxGenerationRecord
    ) -> SandboxGenerationRecord:
        """Persist bounded exponential retry timing for one exact disposing generation."""

        async with self._lock(expected.project_id, expected.thread_id):
            current = await self.get(expected.project_id, expected.thread_id)
            if current != expected or expected.state not in {"disposing", "quarantined"}:
                raise SandboxMappingConflict()
            attempts = expected.cleanup_attempts + 1
            delay = min(
                _CLEANUP_RETRY_MAX_SECONDS,
                _CLEANUP_RETRY_BASE_SECONDS
                * (2 ** min(expected.cleanup_attempts, 6)),
            )
            payload = expected.storage_value()
            payload["cleanupAttempts"] = attempts
            payload["retryAfter"] = _utc_string(self._now() + timedelta(seconds=delay))
            payload["updatedAt"] = _utc_string(self._now())
            try:
                replacement = SandboxGenerationRecord.model_validate(payload)
            except ValidationError as error:
                raise SandboxRepositoryError("SANDBOX_MAPPING_TRANSITION_INVALID") from error
            await self._put(replacement)
            return replacement

    async def create_generation(
        self,
        *,
        project_id: UUID,
        workspace_binding_version: int,
        sandbox_id: str,
        lease_id: UUID | None,
        thread_id: UUID | None,
        expected: SandboxGenerationRecord | None,
        permission_profile_revision: int = 1,
        template_id: str,
        template_fingerprint: str,
    ) -> SandboxGenerationRecord:
        """Compatibility helper for deterministic tests and legacy call sites."""

        if thread_id is None:
            raise SandboxRepositoryError("SANDBOX_THREAD_REQUIRED")
        async with self._lock(project_id, thread_id):
            reserved = await self._reserve_locked(
                project_id=project_id,
                workspace_binding_version=workspace_binding_version,
                lease_id=lease_id,
                thread_id=thread_id,
                network_mode="offline",
                permission_profile_revision=permission_profile_revision,
                template_id=template_id,
                template_fingerprint=template_fingerprint,
                expected=expected,
            )
            return await self._replace(reserved, state="active", sandbox_id=sandbox_id)

    async def transition(
        self,
        expected: SandboxGenerationRecord,
        *,
        state: SandboxGenerationState | str,
    ) -> SandboxGenerationRecord:
        """Accept old in-process names while persisting only the v3 state machine."""

        state_map = {
            "running": "active",
            "interrupted": "idle",
            "recovery_required": "quarantined",
            "cleanup_required": "disposing",
            "killed": "disposed",
        }
        normalized = state_map.get(state, state)
        if normalized not in {"active", "idle", "disposing", "disposed", "quarantined"}:
            raise SandboxRepositoryError("SANDBOX_MAPPING_TRANSITION_INVALID")
        return await self._mark_state(
            expected,
            normalized,  # type: ignore[arg-type]
            clear_sandbox_id=normalized == "disposed",
            clear_lease_id=normalized == "disposed" or state == "idle",
        )

    async def rebind_run(
        self, expected: SandboxGenerationRecord, *, lease_id: UUID
    ) -> SandboxGenerationRecord:
        """Rebind a running sandbox generation to a new run lease within the same thread."""

        async with self._lock(expected.project_id, expected.thread_id):
            current = await self.get(expected.project_id, expected.thread_id)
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
        async with self._lock(expected.project_id, expected.thread_id):
            current = await self.get(expected.project_id, expected.thread_id)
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
        project_id: UUID,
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
        current = await self.get(project_id, thread_id)
        if current != expected:
            raise SandboxMappingConflict()
        if current is not None and current.state in _MUTABLE_STATES:
            raise SandboxMappingConflict()
        if current is not None and (
            current.thread_id != thread_id or current.project_id != project_id
        ):
            raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID")
        record = SandboxGenerationRecord(
            schemaVersion=SANDBOX_SCHEMA_VERSION,
            projectId=project_id,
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
            raise SandboxRepositoryError("SANDBOX_MAPPING_TRANSITION_INVALID") from error
        await self._put(replacement)
        return replacement

    async def _get_by_key(self, key: str) -> SandboxMappingRecord | None:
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

    def _parse_record(self, value: Any, key: str) -> SandboxMappingRecord:
        if not isinstance(value, Mapping):
            raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID")
        schema_version = value.get("schemaVersion")
        try:
            if schema_version == SANDBOX_SCHEMA_VERSION:
                record: SandboxMappingRecord = SandboxGenerationRecord.model_validate(value)
            elif schema_version == _LEGACY_V1_SCHEMA_VERSION:
                record = LegacySandboxGenerationRecord.model_validate(value)
            elif schema_version == _LEGACY_V2_SCHEMA_VERSION:
                record = LegacyProjectSandboxGenerationRecord.model_validate(value)
            else:
                raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID")
        except SandboxRepositoryError:
            raise
        except ValidationError as error:
            raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID") from error
        if isinstance(record, SandboxGenerationRecord):
            if key != sandbox_mapping_key(record.project_id, record.thread_id):
                raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID")
        elif key != legacy_sandbox_mapping_key(record.project_id):
            raise SandboxRepositoryError("SANDBOX_MAPPING_INVALID")
        return record

    def _lock(self, project_id: UUID, thread_id: UUID) -> asyncio.Lock:
        # Public SDK and ServerRuntime adapters can be distinct Python objects.
        return _LOCKS.setdefault(sandbox_mapping_key(project_id, thread_id), asyncio.Lock())

    def _legacy_lock(self, project_id: UUID) -> asyncio.Lock:
        return _LOCKS.setdefault(f"legacy:{project_id}", asyncio.Lock())

    async def _put(self, record: SandboxGenerationRecord) -> None:
        if self._store is None:
            raise SandboxRepositoryError("SANDBOX_STORE_UNAVAILABLE")
        try:
            await self._store.aput(
                SANDBOX_MAPPING_NAMESPACE,
                sandbox_mapping_key(record.project_id, record.thread_id),
                record.storage_value(),
                index=False,
            )
        except Exception as error:
            raise SandboxRepositoryError("SANDBOX_STORE_UNAVAILABLE") from error

    async def _put_legacy(self, record: LegacyProjectSandboxGenerationRecord) -> None:
        if self._store is None:
            raise SandboxRepositoryError("SANDBOX_STORE_UNAVAILABLE")
        try:
            await self._store.aput(
                SANDBOX_MAPPING_NAMESPACE,
                legacy_sandbox_mapping_key(record.project_id),
                record.storage_value(),
                index=False,
            )
        except Exception as error:
            raise SandboxRepositoryError("SANDBOX_STORE_UNAVAILABLE") from error
