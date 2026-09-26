from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from langgraph.store.memory import InMemoryStore

from app.project_runtime.sandbox.policy import SandboxRetentionPolicy
from app.project_runtime.sandbox.reconciler import (
    LangGraphThreadLifecycleReader,
    TaskSandboxReconciler,
    ThreadLifecycleState,
)
from app.project_runtime.sandbox.repository import (
    SANDBOX_MAPPING_NAMESPACE,
    LegacyProjectSandboxGenerationRecord,
    SandboxStoreRepository,
    legacy_sandbox_mapping_key,
)
from app.project_runtime.workspace_draft import DraftReference


def _policy() -> SandboxRetentionPolicy:
    return SandboxRetentionPolicy.model_validate_json(
        """{
          "schemaVersion":1,"idleGraceSeconds":10,"maxLiveInstances":3,
          "followUpGapSamples":20,"followUpGapP50Seconds":5,
          "followUpGapP75Seconds":10,"followUpGapP95Seconds":15,
          "simultaneousLiveSamples":20,"simultaneousLiveP50":1,
          "simultaneousLiveP95":2,"providerQuota":10,
          "estimatedMonthlyIdleCostUsd":2.25,"measuredAt":"2026-09-24"
        }"""
    )


class FakeApi:
    def __init__(self) -> None:
        self.unresolved: tuple[object, ...] = ()
        self.statuses: dict[object, object] = {}
        self.drafts: dict[object, object] = {}

    async def list_unresolved_workspace_run_leases(self):
        return self.unresolved

    async def get_workspace_run_lease(self, lease_id):
        return self.statuses.get(lease_id)

    async def get_workspace_task_draft(self, reference):
        return self.drafts.get(reference.task_id)


class FakeLifecycle:
    def __init__(self, repository: SandboxStoreRepository) -> None:
        self.repository = repository
        self.identity_valid = True
        self.kill_failures = 0
        self.killed: list[object] = []

    async def verify_provider_identity(self, record):
        return self.identity_valid

    async def kill(self, record):
        self.killed.append(record.generation)
        if self.kill_failures:
            self.kill_failures -= 1
            disposing = record
            if record.state != "disposing":
                disposing = await self.repository.mark_cleanup_required(record)
            await self.repository.schedule_cleanup_retry(disposing)
            raise RuntimeError("provider unavailable")
        disposing = record
        if record.state != "disposing":
            disposing = await self.repository.mark_cleanup_required(record)
        return await self.repository.mark_killed(disposing)

    async def dispose_unknown_create(self, record):
        return False

    async def verify_legacy_provider_identity(self, record):
        return self.identity_valid

    async def kill_legacy(self, record):
        self.killed.append(record.generation)
        cleanup = record
        if record.state != "cleanup_required":
            cleanup = await self.repository.mark_legacy_cleanup_required(record)
        return await self.repository.mark_legacy_killed(cleanup)

    async def dispose_legacy_unknown_create(self, record):
        return False


class FakeThreads:
    def __init__(self) -> None:
        self.states: dict[object, ThreadLifecycleState] = {}

    async def read(self, thread_id):
        return self.states[thread_id]


async def _active_record(repository: SandboxStoreRepository, *, network="offline"):
    project_id, thread_id, lease_id = uuid4(), uuid4(), uuid4()
    reservation = await repository.reserve_generation(
        project_id=project_id,
        workspace_binding_version=1,
        lease_id=lease_id,
        thread_id=thread_id,
        network_mode=network,
        permission_profile_revision=1,
        template_id="workspace-v1",
        template_fingerprint="a" * 64,
        expected=None,
    )
    record = await repository.activate_generation(
        reservation, sandbox_id=f"sandbox-{uuid4()}"
    )
    return record


async def _legacy_record(store, *, state="running", changeset=False):
    project_id, thread_id, lease_id = uuid4(), uuid4(), uuid4()
    payload = {
        "schemaVersion": 2,
        "projectId": str(project_id),
        "workspaceBindingVersion": 1,
        "generation": 2,
        "creationCorrelationId": str(uuid4()),
        "sandboxId": "legacy-sandbox-id",
        "networkMode": "offline",
        "permissionProfileRevision": 1,
        "state": state,
        "leaseId": str(lease_id),
        "threadId": str(thread_id),
        "updatedAt": "2026-09-20T00:00:00Z",
    }
    await store.aput(
        SANDBOX_MAPPING_NAMESPACE,
        legacy_sandbox_mapping_key(project_id),
        payload,
        index=False,
    )
    record = LegacyProjectSandboxGenerationRecord.model_validate(payload)
    unresolved = (
        SimpleNamespace(
            project_id=project_id,
            thread_id=thread_id,
            lease_id=lease_id,
            workspace_binding_version=1,
            sandbox_generation=2,
            state="interrupted",
            changeset_id=uuid4(),
        ),
    ) if changeset else ()
    return record, unresolved


def _status(record, state: str):
    return SimpleNamespace(
        lease_id=record.lease_id,
        project_id=record.project_id,
        thread_id=record.thread_id,
        workspace_binding_version=record.workspace_binding_version,
        sandbox_generation=record.generation,
        state=state,
    )


@pytest.mark.asyncio
async def test_terminal_run_and_completed_task_are_read_back_before_active_becomes_idle():
    now = datetime(2026, 9, 24, tzinfo=UTC)
    repository = SandboxStoreRepository(InMemoryStore(), now=lambda: now)
    record = await _active_record(repository)
    api = FakeApi()
    api.statuses[record.lease_id] = _status(record, "completed")
    threads = FakeThreads()
    threads.states[record.thread_id] = ThreadLifecycleState(
        thread_id=record.thread_id, status="idle", draft_reference=None
    )
    lifecycle = FakeLifecycle(repository)
    reconciler = TaskSandboxReconciler(
        api=api,
        repository=repository,
        lifecycle=lifecycle,
        threads=threads,
        policy=_policy(),
        now=lambda: now,
    )

    first = await reconciler.reconcile_once()

    idle = await repository.get(record.project_id, record.thread_id)
    assert first.settled == 1
    assert idle is not None and idle.state == "idle" and idle.lease_id is None
    assert lifecycle.killed == []

    now += timedelta(seconds=11)
    second = await reconciler.reconcile_once()
    assert second.disposed == 1
    assert lifecycle.killed == [record.generation]


@pytest.mark.asyncio
async def test_missing_measurement_reclaims_only_after_durable_idle_verification():
    now = datetime(2026, 9, 24, tzinfo=UTC)
    repository = SandboxStoreRepository(InMemoryStore(), now=lambda: now)
    record = await _active_record(repository)
    api = FakeApi()
    threads = FakeThreads()
    threads.states[record.thread_id] = ThreadLifecycleState(
        thread_id=record.thread_id, status="idle", draft_reference=None
    )
    lifecycle = FakeLifecycle(repository)
    reconciler = TaskSandboxReconciler(
        api=api,
        repository=repository,
        lifecycle=lifecycle,
        threads=threads,
        policy=None,
        now=lambda: now,
    )

    # An unverified lease must keep the active generation alive.
    assert (await reconciler.reconcile_once()).retained == 1
    assert lifecycle.killed == []

    api.statuses[record.lease_id] = _status(record, "completed")
    assert (await reconciler.reconcile_once()).settled == 1
    assert lifecycle.killed == []
    assert (await reconciler.reconcile_once()).disposed == 1
    assert lifecycle.killed == [record.generation]


@pytest.mark.asyncio
async def test_busy_or_unverifiable_thread_is_never_killed_or_marked_idle():
    repository = SandboxStoreRepository(InMemoryStore())
    record = await _active_record(repository)
    api = FakeApi()
    api.unresolved = (
        SimpleNamespace(
            project_id=record.project_id,
            thread_id=record.thread_id,
            lease_id=record.lease_id,
            workspace_binding_version=1,
            sandbox_generation=record.generation,
            state="active",
            changeset_id=None,
        ),
    )
    threads = FakeThreads()
    threads.states[record.thread_id] = ThreadLifecycleState(
        thread_id=record.thread_id, status="busy", draft_reference=None
    )
    lifecycle = FakeLifecycle(repository)
    reconciler = TaskSandboxReconciler(
        api=api,
        repository=repository,
        lifecycle=lifecycle,
        threads=threads,
        policy=_policy(),
    )

    summary = await reconciler.reconcile_once()

    current = await repository.get(record.project_id, record.thread_id)
    assert summary.retained == 1
    assert current == record
    assert lifecycle.killed == []


@pytest.mark.asyncio
async def test_interrupt_draft_is_sealed_before_idle_and_then_can_be_reclaimed():
    now = datetime(2026, 9, 24, tzinfo=UTC)
    repository = SandboxStoreRepository(InMemoryStore(), now=lambda: now)
    record = await _active_record(repository)
    draft = DraftReference(
        task_id=uuid4(),
        logical_run_id=uuid4(),
        interrupt_id="interrupt-1",
        overlay_version=2,
    )
    api = FakeApi()
    api.unresolved = (
        SimpleNamespace(
            project_id=record.project_id,
            thread_id=record.thread_id,
            lease_id=record.lease_id,
            workspace_binding_version=1,
            sandbox_generation=record.generation,
            state="interrupted",
            changeset_id=None,
        ),
    )
    api.statuses[record.lease_id] = _status(record, "interrupted")
    api.drafts[draft.task_id] = SimpleNamespace(
        task_id=draft.task_id,
        logical_run_id=draft.logical_run_id,
        interrupt_id=draft.interrupt_id,
        overlay_version=draft.overlay_version,
        state="sealed",
    )
    threads = FakeThreads()
    threads.states[record.thread_id] = ThreadLifecycleState(
        thread_id=record.thread_id, status="interrupted", draft_reference=draft
    )
    lifecycle = FakeLifecycle(repository)
    reconciler = TaskSandboxReconciler(
        api=api,
        repository=repository,
        lifecycle=lifecycle,
        threads=threads,
        policy=_policy(),
        now=lambda: now,
    )

    settled = await reconciler.reconcile_once()
    idle = await repository.get(record.project_id, record.thread_id)
    assert settled.settled == 1
    assert idle is not None and idle.state == "idle" and idle.lease_id == record.lease_id
    assert lifecycle.killed == []

    now += timedelta(seconds=11)
    disposed = await reconciler.reconcile_once()
    assert disposed.disposed == 1
    assert lifecycle.killed == [record.generation]


@pytest.mark.asyncio
async def test_failed_provider_kill_is_persisted_and_retried_after_backoff():
    now = datetime(2026, 9, 24, tzinfo=UTC)
    repository = SandboxStoreRepository(InMemoryStore(), now=lambda: now)
    record = await _active_record(repository)
    idle = await repository.mark_idle(record)
    now += timedelta(seconds=11)
    api = FakeApi()
    threads = FakeThreads()
    threads.states[record.thread_id] = ThreadLifecycleState(
        thread_id=record.thread_id, status="idle", draft_reference=None
    )
    lifecycle = FakeLifecycle(repository)
    lifecycle.kill_failures = 1
    reconciler = TaskSandboxReconciler(
        api=api,
        repository=repository,
        lifecycle=lifecycle,
        threads=threads,
        policy=_policy(),
        now=lambda: now,
    )

    failed = await reconciler.reconcile_once()
    disposing = await repository.get(record.project_id, record.thread_id)
    assert failed.failed == 1
    assert disposing is not None and disposing.state == "disposing"
    assert disposing.cleanup_attempts == 1
    assert disposing.retry_after == now + timedelta(seconds=15)
    assert idle.state == "idle"

    deferred = await reconciler.reconcile_once()
    assert deferred.retry_deferred == 1
    assert lifecycle.killed == [record.generation]

    now += timedelta(seconds=15)
    retried = await reconciler.reconcile_once()
    assert retried.disposed == 1
    assert lifecycle.killed == [record.generation, record.generation]


@pytest.mark.asyncio
async def test_sdk_reader_uses_a_narrow_status_and_draft_projection():
    thread_id = uuid4()
    draft = DraftReference(
        task_id=uuid4(),
        logical_run_id=uuid4(),
        interrupt_id="interrupt-2",
        overlay_version=1,
    )

    class Threads:
        query = None

        async def search(self, **kwargs):
            self.query = kwargs
            return [
                {
                    "thread_id": str(thread_id),
                    "status": "interrupted",
                    "extracted": {"workspaceDraft": draft.storage_value()},
                }
            ]

    sdk = SimpleNamespace(threads=Threads())
    state = await LangGraphThreadLifecycleReader(sdk).read(thread_id)

    assert state == ThreadLifecycleState(
        thread_id=thread_id, status="interrupted", draft_reference=draft
    )
    assert sdk.threads.query["select"] == ["thread_id", "status"]
    assert sdk.threads.query["extract"] == {
        "workspaceDraft": "values.workspace_draft"
    }


@pytest.mark.asyncio
async def test_legacy_project_mapping_with_unresolved_changeset_is_preserved():
    store = InMemoryStore()
    repository = SandboxStoreRepository(store)
    record, unresolved = await _legacy_record(store, changeset=True)
    api = FakeApi()
    api.unresolved = unresolved
    lifecycle = FakeLifecycle(repository)
    threads = FakeThreads()
    threads.states[record.thread_id] = ThreadLifecycleState(
        thread_id=record.thread_id, status="interrupted", draft_reference=None
    )
    reconciler = TaskSandboxReconciler(
        api=api,
        repository=repository,
        lifecycle=lifecycle,
        threads=threads,
        policy=_policy(),
    )

    summary = await reconciler.reconcile_once()

    assert summary.retained == 1
    assert lifecycle.killed == []
    assert await repository.get_legacy_for_migration(record.project_id) == record


@pytest.mark.asyncio
async def test_completed_legacy_generation_is_killed_only_after_thread_readback():
    now = datetime(2026, 9, 24, tzinfo=UTC)
    store = InMemoryStore()
    repository = SandboxStoreRepository(store, now=lambda: now)
    record, _ = await _legacy_record(store)
    api = FakeApi()
    api.statuses[record.lease_id] = SimpleNamespace(
        lease_id=record.lease_id,
        project_id=record.project_id,
        thread_id=record.thread_id,
        workspace_binding_version=1,
        sandbox_generation=record.generation,
        state="completed",
    )
    lifecycle = FakeLifecycle(repository)
    threads = FakeThreads()
    threads.states[record.thread_id] = ThreadLifecycleState(
        thread_id=record.thread_id, status="idle", draft_reference=None
    )
    reconciler = TaskSandboxReconciler(
        api=api,
        repository=repository,
        lifecycle=lifecycle,
        threads=threads,
        policy=_policy(),
        now=lambda: now,
    )

    summary = await reconciler.reconcile_once()

    killed = await repository.get_legacy_for_migration(record.project_id)
    assert summary.disposed == 1
    assert lifecycle.killed == [record.generation]
    assert killed is not None and killed.state == "killed" and killed.sandbox_id is None


@pytest.mark.asyncio
async def test_legacy_cleanup_required_reconciles_without_retention_measurement():
    now = datetime(2026, 9, 24, tzinfo=UTC)
    store = InMemoryStore()
    repository = SandboxStoreRepository(store, now=lambda: now)
    record, _ = await _legacy_record(store, state="cleanup_required")
    api = FakeApi()
    api.statuses[record.lease_id] = _status(record, "completed")
    threads = FakeThreads()
    threads.states[record.thread_id] = ThreadLifecycleState(
        thread_id=record.thread_id, status="idle", draft_reference=None
    )
    lifecycle = FakeLifecycle(repository)
    reconciler = TaskSandboxReconciler(
        api=api,
        repository=repository,
        lifecycle=lifecycle,
        threads=threads,
        policy=None,
        now=lambda: now,
    )

    summary = await reconciler.reconcile_once()

    assert summary.disposed == 1
    assert summary.failed == 0
    assert lifecycle.killed == [record.generation]
