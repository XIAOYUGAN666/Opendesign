from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Literal
from urllib.parse import quote
from uuid import UUID

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from app.workspaces.http_client import _read_timing, workspace_runtime_http_client

from app.workspace_runtime.environment import ApiServerEnvironment
from app.workspace_runtime.session import (
    WorkspaceLease,
    WorkspaceSnapshot,
    WorkspaceStageOperation,
)
from app.workspace_runtime.types import WorkspaceRuntimeBinding, WorkspaceRuntimeClientError
from app.workspace_runtime.workspace_draft import DraftReference
from app.workspace_runtime.filesystem.sync import (
    SnapshotEntry,
    SnapshotPage,
    WorkspaceTaskPage,
)

_CONNECT_TIMEOUT_SECONDS = 2.0
_READ_TIMEOUT_SECONDS = 3.0
_TOTAL_TIMEOUT_SECONDS = 5.0
_MAX_RESPONSE_BYTES = 64 * 1024
_MAX_RAW_RESPONSE_BYTES = 32 * 1024 * 1024
_MAX_EXPORT_BYTES = 512 * 1024 * 1024
_SAFE_API_ERROR_CATEGORIES = frozenset(
    {
        "WORKSPACE_NOT_FOUND",
        "WORKSPACE_UNAVAILABLE",
        "WORKSPACE_ARCHIVED",
        "WORKSPACE_BINDING_CHANGED",
        "WORKSPACE_BUSY",
        "WORKSPACE_SYNC_CONFLICT",
        "WORKSPACE_APPLY_RECOVERY_REQUIRED",
        "WORKSPACE_RUN_LEASE_NOT_FOUND",
        "WORKSPACE_RUN_LEASE_STATE_MISMATCH",
        "WORKSPACE_RUN_LEASE_STALE",
        "WORKSPACE_RUN_LEASE_TERMINAL",
        "WORKSPACE_SNAPSHOT_NOT_FOUND",
        "WORKSPACE_SNAPSHOT_ENTRY_NOT_FOUND",
        "WORKSPACE_CHANGESET_NOT_FOUND",
        "WORKSPACE_CHANGE_OPERATION_NOT_FOUND",
        "WORKSPACE_CHANGESET_INVALID",
        "WORKSPACE_CHANGE_CONTENT_INVALID",
        "WORKSPACE_TASK_NOT_FOUND",
        "WORKSPACE_TASK_EXPIRED",
        "WORKSPACE_TASK_VERSION_MISMATCH",
        "WORKSPACE_TASK_STAGE_CONFLICT",
        "WORKSPACE_TASK_OVERLAY_STAGE_NOT_FOUND",
    }
)


class _StrictApiModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class _LeaseResponse(_StrictApiModel):
    schema_version: Literal[1] = Field(alias="schemaVersion")
    lease_id: UUID = Field(alias="leaseId")
    workspace_id: UUID = Field(alias="workspaceId")
    thread_id: UUID = Field(alias="threadId")
    run_id: UUID = Field(alias="runId")
    workspace_binding_version: int = Field(alias="workspaceBindingVersion", gt=0)
    workspace_revision: int = Field(alias="workspaceRevision", gt=0)
    sync_policy_version: int = Field(alias="syncPolicyVersion", gt=0)
    state: Literal[
        "preparing",
        "active",
        "staging",
        "applying",
        "completed",
        "interrupted",
        "aborted",
        "recovery_required",
    ]
    heartbeat_deadline: str | None = Field(alias="heartbeatDeadline")
    sandbox_generation: int | None = Field(default=None, alias="sandboxGeneration", gt=0)


class WorkspaceRunLeaseStatus(_LeaseResponse):
    """One exact run lease, including its authoritative terminal state."""


class _SnapshotResponse(_StrictApiModel):
    schema_version: Literal[1] = Field(alias="schemaVersion")
    snapshot_id: UUID = Field(alias="snapshotId")
    workspace_id: UUID = Field(alias="workspaceId")
    workspace_binding_version: int = Field(alias="workspaceBindingVersion", gt=0)
    workspace_revision: int = Field(alias="workspaceRevision", gt=0)
    sync_policy_version: int = Field(alias="syncPolicyVersion", gt=0)
    state: Literal["capturing", "committed", "invalidated"]
    manifest_digest: str = Field(alias="manifestDigest", pattern=r"^[0-9a-f]{64}$")


class _SnapshotEntryResponse(_StrictApiModel):
    entry_id: UUID = Field(alias="entryId")
    relative_path: str = Field(alias="relativePath")
    size_bytes: int = Field(alias="sizeBytes", ge=0)
    sha256: str = Field(alias="sha256", pattern=r"^[0-9a-f]{64}$")


class _SnapshotPageResponse(_StrictApiModel):
    schema_version: Literal[1] = Field(alias="schemaVersion")
    snapshot_id: UUID = Field(alias="snapshotId")
    manifest_digest: str = Field(alias="manifestDigest", pattern=r"^[0-9a-f]{64}$")
    items: tuple[_SnapshotEntryResponse, ...]
    next_cursor: int | None = Field(alias="nextCursor", ge=0)


class WorkspaceTaskView(_StrictApiModel):
    schema_version: Literal[1] = Field(alias="schemaVersion")
    task_id: UUID = Field(alias="taskId")
    workspace_id: UUID = Field(alias="workspaceId")
    workspace_binding_id: UUID = Field(alias="workspaceBindingId")
    thread_id: UUID = Field(alias="threadId")
    workspace_binding_version: int = Field(alias="workspaceBindingVersion", gt=0)
    base_snapshot_id: UUID | None = Field(alias="baseSnapshotId")
    workspace_revision: int | None = Field(alias="workspaceRevision", gt=0)
    manifest_digest: str | None = Field(
        alias="manifestDigest", pattern=r"^[0-9a-f]{64}$"
    )
    overlay_version: int = Field(alias="overlayVersion", ge=0)
    last_activity_at: str = Field(alias="lastActivityAt")
    expires_at: str = Field(alias="expiresAt")


class _WorkspaceTaskDraftResponse(_StrictApiModel):
    schema_version: Literal[1] = Field(alias="schemaVersion")
    task_id: UUID = Field(alias="taskId")
    logical_run_id: UUID = Field(alias="logicalRunId")
    interrupt_id: str = Field(
        alias="interruptId", min_length=1, max_length=128, pattern=r"^[A-Za-z0-9._:-]+$"
    )
    overlay_version: int = Field(alias="overlayVersion", ge=1)
    state: Literal["sealed"]


class _WorkspaceTaskEntryResponse(_StrictApiModel):
    entry_id: UUID = Field(alias="entryId")
    relative_path: str = Field(alias="relativePath")
    size_bytes: int = Field(alias="sizeBytes", ge=0)
    sha256: str = Field(alias="sha256", pattern=r"^[0-9a-f]{64}$")


class _WorkspaceTaskPageResponse(_StrictApiModel):
    schema_version: Literal[1] = Field(alias="schemaVersion")
    task_id: UUID = Field(alias="taskId")
    overlay_version: int = Field(alias="overlayVersion", ge=0)
    items: tuple[_WorkspaceTaskEntryResponse, ...]
    next_cursor: int | None = Field(alias="nextCursor", ge=0)


class _WorkspaceTaskOverlayOperationResponse(_StrictApiModel):
    client_operation_id: UUID = Field(alias="clientOperationId")
    operation_id: UUID = Field(alias="operationId")
    content_required: bool = Field(alias="contentRequired")


class _WorkspaceTaskOverlayStageResponse(_StrictApiModel):
    schema_version: Literal[1] = Field(alias="schemaVersion")
    stage_id: UUID = Field(alias="stageId")
    task_id: UUID = Field(alias="taskId")
    expected_overlay_version: int = Field(alias="expectedOverlayVersion", ge=0)
    state: Literal["staging", "sealed"]
    operations: tuple[_WorkspaceTaskOverlayOperationResponse, ...]


class _ChangeSetOperationResponse(_StrictApiModel):
    client_operation_id: UUID = Field(alias="clientOperationId")
    operation_id: UUID = Field(alias="operationId")
    content_required: bool = Field(alias="contentRequired")


class _ChangeSetResponse(_StrictApiModel):
    schema_version: Literal[1] = Field(alias="schemaVersion")
    changeset_id: UUID = Field(alias="changesetId")
    lease_id: UUID = Field(alias="leaseId")
    snapshot_id: UUID = Field(alias="snapshotId")
    sandbox_generation: int = Field(alias="sandboxGeneration", gt=0)
    state: Literal[
        "staging",
        "ready",
        "applying",
        "applied",
        "conflicted",
        "abandoned",
        "expired",
        "recovery_required",
    ]
    expires_at: str | None = Field(alias="expiresAt")
    operations: tuple[_ChangeSetOperationResponse, ...]


class UnresolvedWorkspaceLease(_StrictApiModel):
    schema_version: Literal[1] = Field(alias="schemaVersion")
    lease_id: UUID = Field(alias="leaseId")
    workspace_id: UUID = Field(alias="workspaceId")
    thread_id: UUID = Field(alias="threadId")
    workspace_binding_version: int = Field(alias="workspaceBindingVersion", gt=0)
    state: Literal[
        "preparing",
        "active",
        "staging",
        "applying",
        "interrupted",
        "recovery_required",
    ]
    heartbeat_deadline: str | None = Field(alias="heartbeatDeadline")
    snapshot_id: UUID | None = Field(alias="snapshotId")
    sandbox_generation: int | None = Field(alias="sandboxGeneration", gt=0)
    changeset_id: UUID | None = Field(alias="changeSetId")
    changeset_state: (
        Literal[
            "staging",
            "ready",
            "applying",
            "conflicted",
            "recovery_required",
        ]
        | None
    ) = Field(alias="changeSetState")


class ApiServerWorkspaceClient:
    def __init__(
        self,
        environment: ApiServerEnvironment,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._environment = environment
        self._transport = transport

    async def get_runtime_binding(
        self,
        workspace_id: UUID,
        workspace_binding_version: int,
    ) -> WorkspaceRuntimeBinding:
        response = await self._request(
            "GET",
            f"/api/internal/v1/workspaces/{workspace_id}/runtime-binding",
            params={"bindingVersion": workspace_binding_version},
        )
        if response.status_code != httpx.codes.OK:
            raise _api_error(response)
        payload = await _read_json(response)
        try:
            binding = WorkspaceRuntimeBinding.model_validate(payload)
        except ValidationError as error:
            raise WorkspaceRuntimeClientError(
                "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"
            ) from error
        if (
            binding.workspace_id != workspace_id
            or binding.workspace_binding_version != workspace_binding_version
        ):
            raise WorkspaceRuntimeClientError("WORKSPACE_BINDING_CHANGED")
        return binding

    async def acquire_workspace_run_lease(
        self,
        *,
        workspace_id: UUID,
        thread_id: UUID,
        run_id: UUID,
        workspace_binding_version: int,
    ) -> WorkspaceLease:
        response = await self._request(
            "POST",
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-run-leases",
            json={
                "threadId": str(thread_id),
                "runId": str(run_id),
                "workspaceBindingVersion": workspace_binding_version,
            },
        )
        return _to_lease(await _lease_payload(response), expected_workspace_id=workspace_id)

    async def capture_workspace_snapshot(self, lease_id: UUID) -> WorkspaceSnapshot:
        response = await self._request(
            "POST", f"/api/internal/v1/workspace-run-leases/{lease_id}/snapshots"
        )
        payload = await _read_json(response)
        try:
            snapshot = _SnapshotResponse.model_validate(payload)
        except ValidationError as error:
            raise WorkspaceRuntimeClientError(
                "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"
            ) from error
        if snapshot.state != "committed":
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        return WorkspaceSnapshot(snapshot_id=snapshot.snapshot_id)

    async def list_snapshot_entries(
        self, snapshot_id: UUID, cursor: int | None
    ) -> SnapshotPage:
        params = {} if cursor is None else {"cursor": cursor}
        response = await self._request(
            "GET",
            f"/api/internal/v1/workspace-snapshots/{snapshot_id}/files",
            params=params,
        )
        payload = await _read_json(response)
        try:
            page = _SnapshotPageResponse.model_validate(payload)
        except ValidationError as error:
            raise WorkspaceRuntimeClientError(
                "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"
            ) from error
        if page.snapshot_id != snapshot_id:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        return SnapshotPage(
            entries=tuple(
                SnapshotEntry(
                    entry_id=item.entry_id,
                    relative_path=item.relative_path,
                    size_bytes=item.size_bytes,
                    sha256=item.sha256,
                )
                for item in page.items
            ),
            next_cursor=page.next_cursor,
        )

    async def read_snapshot_entry(self, snapshot_id: UUID, entry_id: UUID) -> bytes:
        response = await self._request(
            "GET",
            f"/api/internal/v1/workspace-snapshots/{snapshot_id}/files/{entry_id}",
        )
        return await _read_raw(response)

    async def open_workspace_task(
        self,
        *,
        workspace_id: UUID,
        thread_id: UUID,
        workspace_binding_version: int,
    ) -> WorkspaceTaskView:
        response = await self._request(
            "POST",
            f"/api/internal/v1/workspaces/{workspace_id}/workspace-tasks",
            json={
                "threadId": str(thread_id),
                "workspaceBindingVersion": workspace_binding_version,
            },
        )
        task = _workspace_task_payload(await _read_json(response))
        if (
            task.workspace_id != workspace_id
            or task.thread_id != thread_id
            or task.workspace_binding_version != workspace_binding_version
        ):
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        return task

    async def get_workspace_task_draft(self, reference: DraftReference) -> None:
        response = await self._request(
            "GET",
            f"/api/internal/v1/workspace-tasks/{reference.task_id}/drafts/"
            f"{reference.logical_run_id}/{quote(reference.interrupt_id, safe='')}",
        )
        try:
            draft = _WorkspaceTaskDraftResponse.model_validate(await _read_json(response))
        except ValidationError as error:
            raise WorkspaceRuntimeClientError(
                "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"
            ) from error
        if (
            draft.task_id != reference.task_id
            or draft.logical_run_id != reference.logical_run_id
            or draft.interrupt_id != reference.interrupt_id
            or draft.overlay_version != reference.overlay_version
            or draft.state != "sealed"
        ):
            raise WorkspaceRuntimeClientError("WORKSPACE_TASK_OVERLAY_STAGE_NOT_FOUND")

    async def refresh_workspace_task(
        self, task_id: UUID, *, lease_id: UUID
    ) -> WorkspaceTaskView:
        response = await self._request(
            "POST",
            f"/api/internal/v1/workspace-tasks/{task_id}/refresh",
            json={"leaseId": str(lease_id)},
        )
        task = _workspace_task_payload(await _read_json(response))
        if task.task_id != task_id or task.base_snapshot_id is None:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        return task

    async def list_workspace_task_entries(
        self, task_id: UUID, cursor: int | None
    ) -> WorkspaceTaskPage:
        params = {} if cursor is None else {"cursor": cursor}
        response = await self._request(
            "GET",
            f"/api/internal/v1/workspace-tasks/{task_id}/files",
            params=params,
        )
        payload = await _read_json(response)
        try:
            page = _WorkspaceTaskPageResponse.model_validate(payload)
        except ValidationError as error:
            raise WorkspaceRuntimeClientError(
                "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"
            ) from error
        if page.task_id != task_id:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        return WorkspaceTaskPage(
            task_id=page.task_id,
            overlay_version=page.overlay_version,
            entries=tuple(
                SnapshotEntry(
                    entry_id=item.entry_id,
                    relative_path=item.relative_path,
                    size_bytes=item.size_bytes,
                    sha256=item.sha256,
                )
                for item in page.items
            ),
            next_cursor=page.next_cursor,
        )

    async def read_workspace_task_entry(
        self, task_id: UUID, entry_id: UUID
    ) -> bytes:
        response = await self._request(
            "GET",
            f"/api/internal/v1/workspace-tasks/{task_id}/files/{entry_id}",
        )
        return await _read_raw(response)

    async def stage_workspace_task_overlay(
        self,
        task_id: UUID,
        *,
        lease_id: UUID,
        expected_overlay_version: int,
        logical_run_id: UUID,
        interrupt_id: str | None,
        operations: tuple[WorkspaceStageOperation, ...],
    ) -> tuple[UUID, dict[UUID, tuple[UUID, bool]]]:
        body: dict[str, object] = {
            "leaseId": str(lease_id),
            "expectedOverlayVersion": expected_overlay_version,
            "logicalRunId": str(logical_run_id),
            "operations": [_stage_operation_payload(operation) for operation in operations],
        }
        if interrupt_id is not None:
            body["interruptId"] = interrupt_id
        response = await self._request(
            "POST",
            f"/api/internal/v1/workspace-tasks/{task_id}/overlay-stages",
            json=body,
        )
        payload = await _read_json(response)
        try:
            stage = _WorkspaceTaskOverlayStageResponse.model_validate(payload)
        except ValidationError as error:
            raise WorkspaceRuntimeClientError(
                "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"
            ) from error
        if (
            stage.task_id != task_id
            or stage.expected_overlay_version != expected_overlay_version
            or len(stage.operations) != len(operations)
            or {
                item.client_operation_id for item in stage.operations
            }
            != {item.client_operation_id for item in operations}
        ):
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        return (
            stage.stage_id,
            {
                item.client_operation_id: (item.operation_id, item.content_required)
                for item in stage.operations
            },
        )

    async def upload_workspace_task_overlay_content(
        self,
        task_id: UUID,
        stage_id: UUID,
        operation_id: UUID,
        content: bytes,
    ) -> None:
        if len(content) > _MAX_RAW_RESPONSE_BYTES:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        response = await self._request(
            "PUT",
            f"/api/internal/v1/workspace-tasks/{task_id}/overlay-stages/{stage_id}/contents/{operation_id}",
            content=content,
            headers={"Content-Type": "application/octet-stream"},
        )
        payload = await _read_json(response)
        try:
            stage = _WorkspaceTaskOverlayStageResponse.model_validate(payload)
        except ValidationError as error:
            raise WorkspaceRuntimeClientError(
                "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"
            ) from error
        if stage.task_id != task_id or stage.stage_id != stage_id:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")

    async def seal_workspace_task_overlay(
        self, task_id: UUID, stage_id: UUID
    ) -> WorkspaceTaskView:
        response = await self._request(
            "POST",
            f"/api/internal/v1/workspace-tasks/{task_id}/overlay-stages/{stage_id}/seal",
        )
        task = _workspace_task_payload(await _read_json(response))
        if task.task_id != task_id:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        return task

    async def abandon_workspace_task_draft(self, reference: DraftReference) -> bool:
        from app.workspace_runtime.types import WorkspaceDraftAbandonReceipt

        response = await self._request(
            "POST",
            f"/api/internal/v1/workspace-tasks/{reference.task_id}/drafts/abandon",
            json={
                "logicalRunId": str(reference.logical_run_id),
                "interruptId": reference.interrupt_id,
                "expectedOverlayVersion": reference.overlay_version,
            },
        )
        try:
            receipt = WorkspaceDraftAbandonReceipt.model_validate(
                await _read_json(response)
            )
        except ValidationError as error:
            raise WorkspaceRuntimeClientError(
                "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"
            ) from error
        if (
            receipt.task_id != reference.task_id
            or receipt.logical_run_id != reference.logical_run_id
            or receipt.interrupt_id != reference.interrupt_id
            or receipt.overlay_version != reference.overlay_version
        ):
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        return receipt.cleanup_complete

    async def commit_workspace_task(
        self,
        task_id: UUID,
        *,
        lease_id: UUID,
        expected_overlay_version: int,
        draft_reference: DraftReference | None = None,
    ) -> str | None:
        body: dict[str, object] = {
            "leaseId": str(lease_id),
            "expectedOverlayVersion": expected_overlay_version,
        }
        if draft_reference is not None:
            body["draftReference"] = draft_reference.storage_value()
        response = await self._request(
            "POST",
            f"/api/internal/v1/workspace-tasks/{task_id}/commit",
            json=body,
        )
        payload = await _read_json(response)
        if payload is None:
            return None
        try:
            changeset = _ChangeSetResponse.model_validate(payload)
        except ValidationError as error:
            raise WorkspaceRuntimeClientError(
                "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"
            ) from error
        if changeset.lease_id != lease_id or changeset.state not in {
            "applied",
            "conflicted",
        }:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        return changeset.state

    async def heartbeat_workspace_run_lease(
        self,
        lease_id: UUID,
        *,
        state: str,
        sandbox_generation: int | None,
    ) -> None:
        response = await self._request(
            "POST",
            f"/api/internal/v1/workspace-run-leases/{lease_id}/heartbeat",
            json={"state": state, "sandboxGeneration": sandbox_generation},
        )
        await _lease_payload(response)

    async def complete_workspace_run_lease(self, lease_id: UUID) -> None:
        await self._lease_transition(lease_id, "complete")

    async def interrupt_workspace_run_lease(self, lease_id: UUID) -> None:
        await self._lease_transition(lease_id, "interrupt")

    async def abort_workspace_run_lease(self, lease_id: UUID) -> None:
        await self._lease_transition(lease_id, "abort")

    async def stage_workspace_changeset(
        self,
        lease_id: UUID,
        *,
        snapshot_id: UUID,
        sandbox_generation: int,
        operations: tuple[WorkspaceStageOperation, ...],
    ) -> tuple[UUID, dict[UUID, UUID]]:
        response = await self._request(
            "POST",
            f"/api/internal/v1/workspace-run-leases/{lease_id}/changesets",
            json={
                "snapshotId": str(snapshot_id),
                "sandboxGeneration": sandbox_generation,
                "operations": [
                    _stage_operation_payload(operation) for operation in operations
                ],
            },
        )
        payload = await _read_json(response)
        try:
            changeset = _ChangeSetResponse.model_validate(payload)
        except ValidationError as error:
            raise WorkspaceRuntimeClientError(
                "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"
            ) from error
        if changeset.lease_id != lease_id or changeset.snapshot_id != snapshot_id:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        return (
            changeset.changeset_id,
            {
                item.client_operation_id: item.operation_id
                for item in changeset.operations
                if item.content_required
            },
        )

    async def upload_workspace_changeset_content(
        self,
        changeset_id: UUID,
        operation_id: UUID,
        content: bytes,
    ) -> None:
        if len(content) > _MAX_RAW_RESPONSE_BYTES:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        response = await self._request(
            "PUT",
            f"/api/internal/v1/workspace-changesets/{changeset_id}/contents/{operation_id}",
            content=content,
            headers={"Content-Type": "application/octet-stream"},
        )
        await _changeset_payload(response)

    async def apply_workspace_changeset(self, changeset_id: UUID) -> None:
        response = await self._request(
            "POST", f"/api/internal/v1/workspace-changesets/{changeset_id}/apply"
        )
        await _changeset_payload(response)

    async def list_unresolved_workspace_run_leases(
        self,
        *,
        workspace_id: UUID | None = None,
        thread_id: UUID | None = None,
    ) -> tuple[UnresolvedWorkspaceLease, ...]:
        params: dict[str, str] = {}
        if workspace_id is not None:
            params["workspaceId"] = str(workspace_id)
        if thread_id is not None:
            params["threadId"] = str(thread_id)
        response = await self._request(
            "GET", "/api/internal/v1/workspace-run-leases/unresolved", params=params
        )
        payload = await _read_json(response)
        if not isinstance(payload, list):
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        try:
            leases = tuple(
                UnresolvedWorkspaceLease.model_validate(item) for item in payload
            )
        except ValidationError as error:
            raise WorkspaceRuntimeClientError(
                "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"
            ) from error
        if workspace_id is not None and any(
            lease.workspace_id != workspace_id for lease in leases
        ):
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        if thread_id is not None and any(
            lease.thread_id != thread_id for lease in leases
        ):
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        return leases

    async def get_workspace_run_lease(self, lease_id: UUID) -> WorkspaceRunLeaseStatus:
        response = await self._request(
            "GET", f"/api/internal/v1/workspace-run-leases/{lease_id}"
        )
        payload = await _read_json(response)
        try:
            lease = WorkspaceRunLeaseStatus.model_validate(payload)
        except ValidationError as error:
            raise WorkspaceRuntimeClientError(
                "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"
            ) from error
        if lease.lease_id != lease_id:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        return lease

    async def recover_workspace_changeset(self, changeset_id: UUID) -> None:
        response = await self._request(
            "POST", f"/api/internal/v1/workspace-changesets/{changeset_id}/recover"
        )
        await _changeset_payload(response)

    async def abandon_workspace_changeset(self, changeset_id: UUID) -> None:
        response = await self._request(
            "POST", f"/api/internal/v1/workspace-changesets/{changeset_id}/abandon"
        )
        await _changeset_payload(response)

    async def export_workspace_changeset(self, changeset_id: UUID) -> tuple[bytes, str]:
        response = await self._request(
            "GET", f"/api/internal/v1/workspace-changesets/{changeset_id}/export"
        )
        content_disposition = response.headers.get("content-disposition", "")
        prefix = 'attachment; filename="'
        if not content_disposition.startswith(
            prefix
        ) or not content_disposition.endswith('"'):
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        filename = content_disposition.removeprefix(prefix).removesuffix('"')
        if not filename or any(character in filename for character in "/\\\r\n\0"):
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        return await _read_bounded_raw(
            response, maximum_bytes=_MAX_EXPORT_BYTES
        ), filename

    async def _lease_transition(self, lease_id: UUID, action: str) -> None:
        response = await self._request(
            "POST", f"/api/internal/v1/workspace-run-leases/{lease_id}/{action}"
        )
        await _lease_payload(response)

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, object] | None = None,
        json: Mapping[str, object] | None = None,
        content: bytes | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> httpx.Response:
        timeout = httpx.Timeout(
            timeout=_TOTAL_TIMEOUT_SECONDS,
            connect=_CONNECT_TIMEOUT_SECONDS,
            read=_READ_TIMEOUT_SECONDS,
            write=_READ_TIMEOUT_SECONDS,
        )
        try:
            with _read_timing("api-request"):
                async with workspace_runtime_http_client(transport=self._transport) as client:
                    request_headers = {
                        "Authorization": "Bearer "
                        + self._environment.api_server_agent_token.get_secret_value()
                    }
                    if headers is not None:
                        request_headers.update(headers)
                    response = await client.request(
                        method,
                        f"{self._environment.api_server_url}{path}",
                        params=params,
                        json=json,
                        content=content,
                        headers=request_headers,
                        timeout=timeout,
                        follow_redirects=False,
                    )
                    if response.status_code not in {httpx.codes.OK, httpx.codes.CREATED}:
                        raise _api_error(response)
                    return response
        except httpx.TimeoutException as error:
            raise WorkspaceRuntimeClientError("API_SERVER_UNAVAILABLE") from error
        except httpx.HTTPError as error:
            raise WorkspaceRuntimeClientError("API_SERVER_UNAVAILABLE") from error


def _api_error(response: httpx.Response) -> WorkspaceRuntimeClientError:
    category = "API_SERVER_UNAVAILABLE"
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if isinstance(payload, Mapping):
        error = payload.get("error")
        if isinstance(error, Mapping) and isinstance(error.get("category"), str):
            category = error["category"]
    if category not in _SAFE_API_ERROR_CATEGORIES:
        category = "API_SERVER_UNAVAILABLE"
    return WorkspaceRuntimeClientError(category)


async def _read_json(response: httpx.Response) -> object:
    declared_length = response.headers.get("content-length")
    try:
        declared_size = int(declared_length) if declared_length is not None else None
    except ValueError as error:
        raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION") from error
    if declared_size is not None and (
        declared_size < 0 or declared_size > _MAX_RESPONSE_BYTES
    ):
        raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
    content = bytearray()
    async for chunk in response.aiter_bytes():
        content.extend(chunk)
        if len(content) > _MAX_RESPONSE_BYTES:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
    try:
        return json.loads(content)
    except ValueError as error:
        raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION") from error


async def _read_raw(response: httpx.Response) -> bytes:
    return await _read_bounded_raw(
        response, maximum_bytes=_MAX_RAW_RESPONSE_BYTES, exact=True
    )


async def _read_bounded_raw(
    response: httpx.Response,
    *,
    maximum_bytes: int,
    exact: bool = False,
) -> bytes:
    declared_length = response.headers.get("content-length")
    try:
        declared_size = int(declared_length) if declared_length is not None else None
    except ValueError as error:
        raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION") from error
    if declared_size is None or declared_size < 0 or declared_size > maximum_bytes:
        raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
    content = bytearray()
    async for chunk in response.aiter_bytes():
        content.extend(chunk)
        if len(content) > maximum_bytes:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
    if exact and len(content) != declared_size:
        raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
    return bytes(content)


async def _lease_payload(response: httpx.Response) -> _LeaseResponse:
    payload = await _read_json(response)
    try:
        return _LeaseResponse.model_validate(payload)
    except ValidationError as error:
        raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION") from error


async def _changeset_payload(response: httpx.Response) -> _ChangeSetResponse:
    payload = await _read_json(response)
    try:
        return _ChangeSetResponse.model_validate(payload)
    except ValidationError as error:
        raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION") from error


def _workspace_task_payload(payload: object) -> WorkspaceTaskView:
    try:
        return WorkspaceTaskView.model_validate(payload)
    except ValidationError as error:
        raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION") from error


def _to_lease(payload: _LeaseResponse, *, expected_workspace_id: UUID) -> WorkspaceLease:
    if payload.workspace_id != expected_workspace_id:
        raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
    return WorkspaceLease(
        lease_id=payload.lease_id,
        workspace_id=payload.workspace_id,
        thread_id=payload.thread_id,
        workspace_binding_version=payload.workspace_binding_version,
        state=payload.state,
    )


def _stage_operation_payload(operation: WorkspaceStageOperation) -> dict[str, object]:
    payload: dict[str, object] = {
        "clientOperationId": str(operation.client_operation_id),
        "kind": operation.kind,
        "relativePath": operation.relative_path,
    }
    if operation.baseline_sha256 is not None:
        payload["baselineSha256"] = operation.baseline_sha256
    if operation.result_sha256 is not None:
        payload["resultSha256"] = operation.result_sha256
    if operation.size_bytes is not None:
        payload["sizeBytes"] = operation.size_bytes
    return payload
