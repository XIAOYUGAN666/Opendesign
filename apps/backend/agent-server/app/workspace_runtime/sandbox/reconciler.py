from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, Protocol
from uuid import UUID

from app.workspace_runtime.api_server_client import (
    ApiServerWorkspaceClient,
    UnresolvedWorkspaceLease,
    WorkspaceRunLeaseStatus,
)
from app.workspace_runtime.sandbox.lifecycle import WorkspaceSandboxLifecycle
from app.workspace_runtime.sandbox.policy import SandboxRetentionPolicy
from app.workspace_runtime.sandbox.repository import (
    SandboxGenerationRecord,
    SandboxMappingConflict,
    SandboxRepositoryError,
    SandboxStoreRepository,
)
from app.workspace_runtime.workspace_draft import DraftReference

ThreadStatus = Literal["idle", "busy", "interrupted", "error"]


@dataclass(frozen=True, slots=True)
class ThreadLifecycleState:
    thread_id: UUID
    status: ThreadStatus
    draft_reference: DraftReference | None


class ThreadLifecycleReader(Protocol):
    async def read(self, thread_id: UUID) -> ThreadLifecycleState: ...


class LangGraphThreadLifecycleReader:
    """Read only lifecycle status and the exact draft reference via the SDK projection."""

    def __init__(self, client: Any) -> None:
        self._client = client

    async def read(self, thread_id: UUID) -> ThreadLifecycleState:
        try:
            matches = await self._client.threads.search(
                ids=[str(thread_id)],
                limit=1,
                select=["thread_id", "status"],
                extract={"workspaceDraft": "values.workspace_draft"},
            )
        except Exception as error:
            raise SandboxRepositoryError("SANDBOX_THREAD_STATE_UNAVAILABLE") from error
        if not isinstance(matches, list) or len(matches) != 1:
            raise SandboxRepositoryError("SANDBOX_THREAD_STATE_UNAVAILABLE")
        item = matches[0]
        if not isinstance(item, Mapping):
            raise SandboxRepositoryError("SANDBOX_THREAD_STATE_INVALID")
        try:
            returned_id = UUID(str(item.get("thread_id")))
        except (TypeError, ValueError) as error:
            raise SandboxRepositoryError("SANDBOX_THREAD_STATE_INVALID") from error
        status = item.get("status")
        if returned_id != thread_id or status not in {
            "idle",
            "busy",
            "interrupted",
            "error",
        }:
            raise SandboxRepositoryError("SANDBOX_THREAD_STATE_INVALID")
        extracted = item.get("extracted")
        if extracted is None:
            extracted = {}
        if not isinstance(extracted, Mapping):
            raise SandboxRepositoryError("SANDBOX_THREAD_STATE_INVALID")
        draft_payload = extracted.get("workspaceDraft")
        if draft_payload is None:
            draft = None
        else:
            try:
                draft = DraftReference.from_storage(draft_payload)
            except (TypeError, ValueError) as error:
                raise SandboxRepositoryError("SANDBOX_THREAD_STATE_INVALID") from error
        return ThreadLifecycleState(
            thread_id=returned_id,
            status=status,
            draft_reference=draft,
        )


@dataclass(frozen=True, slots=True)
class ReconcileSummary:
    scanned: int = 0
    settled: int = 0
    disposed: int = 0
    retained: int = 0
    retry_deferred: int = 0
    failed: int = 0


class TaskSandboxReconciler:
    """Reclaim exact, durably settled instances without delaying run completion."""

    _MAX_RECORDS_PER_PASS = 32

    def __init__(
        self,
        *,
        api: ApiServerWorkspaceClient,
        repository: SandboxStoreRepository,
        lifecycle: WorkspaceSandboxLifecycle,
        threads: ThreadLifecycleReader,
        policy: SandboxRetentionPolicy | None,
        now: Any | None = None,
    ) -> None:
        self._api = api
        self._repository = repository
        self._lifecycle = lifecycle
        self._threads = threads
        self._policy = policy
        self._now = now or (lambda: datetime.now(UTC))

    async def reconcile_once(self) -> ReconcileSummary:
        records = await self._repository.list_for_recovery()
        leases = await self._api.list_unresolved_workspace_run_leases()
        lease_by_thread: dict[tuple[UUID, UUID], UnresolvedWorkspaceLease] = {}
        for lease in leases:
            key = (lease.workspace_id, lease.thread_id)
            if key in lease_by_thread:
                raise SandboxRepositoryError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
            lease_by_thread[key] = lease

        ordered = sorted(records, key=self._priority)
        counters = {
            "scanned": 0,
            "settled": 0,
            "disposed": 0,
            "retained": 0,
            "retry_deferred": 0,
            "failed": 0,
        }
        for record in ordered[: self._MAX_RECORDS_PER_PASS]:
            counters["scanned"] += 1
            try:
                lease = lease_by_thread.get((record.workspace_id, record.thread_id))
                result = await self._reconcile_record(record, lease)
                counters[result] += 1
            except SandboxMappingConflict:
                counters["retained"] += 1
            except Exception:
                counters["failed"] += 1
        return ReconcileSummary(**counters)

    def _priority(self, record: SandboxGenerationRecord) -> tuple[int, datetime]:
        retry = record.retry_after or record.updated_at
        state_priority = {
            "disposing": 0,
            "quarantined": 0,
            "idle": 1,
            "active": 2,
            "creating": 3,
            "disposed": 4,
        }[record.state]
        return (
            state_priority,
            retry
            if record.state in {"disposing", "quarantined"}
            else record.updated_at,
        )

    async def _reconcile_record(
        self,
        record: SandboxGenerationRecord,
        unresolved: UnresolvedWorkspaceLease | None,
    ) -> Literal["settled", "disposed", "retained", "retry_deferred"]:
        if record.state == "disposed":
            return "retained"
        if record.state == "creating":
            return "retained"
        if record.state in {"disposing", "quarantined"}:
            if record.retry_after is not None and record.retry_after > self._now():
                return "retry_deferred"
            if unresolved is not None:
                durable_interrupt = await self._is_durable_interrupt(record, unresolved)
                durable_conflict = self._matches_record(
                    unresolved, record
                ) and unresolved.changeset_state in {"conflicted", "recovery_required"}
                if not durable_interrupt and not durable_conflict:
                    return "retained"
            if record.sandbox_id is None:
                if record.state != "quarantined":
                    return "retained"
                # A create reservation is written before E2B can be handed to a
                # workspace tool. Its creation marker is enough to resolve it.
                if await self._lifecycle.dispose_unknown_create(record):
                    return "disposed"
                return "retained"
            if not await self._lifecycle.verify_provider_identity(record):
                await self._quarantine(record)
                return "retained"
            await self._lifecycle.kill(record)
            return "disposed"
        if record.state == "active":
            if unresolved is not None:
                if self._matches_record(
                    unresolved, record
                ) and await self._is_durable_interrupt(record, unresolved):
                    idle = await self._repository.mark_idle(record, keep_lease=True)
                    if record.network_mode == "online":
                        return "disposed" if await self._dispose(idle) else "retained"
                    return "settled"
                return "retained"
            status = await self._lease_status(record)
            if status is None or not self._matches_status(status, record):
                return "retained"
            thread = await self._threads.read(record.thread_id)
            if (
                status.state != "completed"
                or thread.status != "idle"
                or thread.draft_reference is not None
            ):
                return "retained"
            await self._repository.mark_idle(record)
            return "settled"
        if record.state == "idle":
            if self._now() - record.updated_at < timedelta(
                seconds=self._policy.idle_grace_seconds if self._policy else 0
            ):
                return "retry_deferred"
            if unresolved is not None:
                if not await self._is_durable_interrupt(record, unresolved):
                    return "retained"
            if record.lease_id is not None:
                status = await self._lease_status(record)
                if status is None or not self._matches_status(status, record):
                    return "retained"
                thread = await self._threads.read(record.thread_id)
                if status.state == "interrupted":
                    if not await self._verified_checkpoint_draft(thread, status):
                        return "retained"
                elif (
                    status.state != "completed"
                    or thread.status != "idle"
                    or thread.draft_reference is not None
                ):
                    return "retained"
            else:
                if unresolved is not None:
                    return "retained"
                thread = await self._threads.read(record.thread_id)
                if thread.status != "idle" or thread.draft_reference is not None:
                    return "retained"
            return "disposed" if await self._dispose(record) else "retained"
        return "retained"

    async def _is_durable_interrupt(
        self,
        record: SandboxGenerationRecord,
        unresolved: UnresolvedWorkspaceLease,
    ) -> bool:
        if (
            not self._matches_record(unresolved, record)
            or unresolved.state != "interrupted"
            or unresolved.changeset_id is not None
        ):
            return False
        status = await self._lease_status(record)
        if status is None or not self._matches_status(status, record):
            return False
        thread = await self._threads.read(record.thread_id)
        if thread.status != "interrupted" or thread.draft_reference is None:
            return False
        return await self._verified_checkpoint_draft(thread, status)

    async def _verified_checkpoint_draft(
        self,
        thread: ThreadLifecycleState,
        status: WorkspaceRunLeaseStatus,
    ) -> bool:
        reference = thread.draft_reference
        if reference is None or status.state != "interrupted":
            return False
        try:
            view = await self._api.get_workspace_task_draft(reference)
        except Exception:
            return False
        return (
            view.task_id == reference.task_id
            and view.logical_run_id == reference.logical_run_id
            and view.interrupt_id == reference.interrupt_id
            and view.overlay_version == reference.overlay_version
            and view.state == "sealed"
        )

    async def _lease_status(
        self, record: SandboxGenerationRecord
    ) -> WorkspaceRunLeaseStatus | None:
        if record.lease_id is None:
            return None
        try:
            return await self._api.get_workspace_run_lease(record.lease_id)
        except Exception:
            return None

    @staticmethod
    def _matches_record(
        lease: UnresolvedWorkspaceLease, record: SandboxGenerationRecord
    ) -> bool:
        return bool(
            record.lease_id == lease.lease_id
            and record.workspace_id == lease.workspace_id
            and record.thread_id == lease.thread_id
            and record.workspace_binding_version == lease.workspace_binding_version
            and record.generation == lease.sandbox_generation
        )

    @staticmethod
    def _matches_status(
        status: WorkspaceRunLeaseStatus, record: SandboxGenerationRecord
    ) -> bool:
        return bool(
            status.lease_id == record.lease_id
            and status.workspace_id == record.workspace_id
            and status.thread_id == record.thread_id
            and status.workspace_binding_version == record.workspace_binding_version
            and status.sandbox_generation == record.generation
        )

    async def _dispose(self, record: SandboxGenerationRecord) -> bool:
        if not await self._lifecycle.verify_provider_identity(record):
            await self._quarantine(record)
            return False
        await self._lifecycle.kill(record)
        return True

    async def _quarantine(self, record: SandboxGenerationRecord) -> None:
        try:
            if record.state == "quarantined":
                quarantined = record
            else:
                quarantined = await self._repository.mark_recovery_required(record)
            await self._repository.schedule_cleanup_retry(quarantined)
        except (SandboxMappingConflict, SandboxRepositoryError):
            return
