"""Billable E2B acceptance for the current Thread-scoped online finish path."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from e2b import AsyncSandbox, SandboxNotFoundException, SandboxQuery
from langgraph.store.memory import InMemoryStore

from app.project_runtime.sandbox.lifecycle import ProjectSandboxLifecycle
from app.project_runtime.sandbox.discovery import creation_metadata
from app.project_runtime.sandbox.reconciler import TaskSandboxReconciler, ThreadLifecycleState
from app.project_runtime.sandbox.repository import (
    SANDBOX_MAPPING_NAMESPACE,
    SandboxStoreRepository,
    legacy_sandbox_mapping_key,
)
from app.project_runtime.session import ProjectExecutionSession
from tests.agent.test_project_runtime_session import FakeApi, FakeSynchronizer, result
from tests.agent.test_task_sandbox_reconciler import FakeApi as ReconcilerFakeApi, FakeThreads, _status


ENABLED = os.getenv("RUN_E2B_LIVE_TESTS") == "1"
if ENABLED and not os.getenv("E2B_API_KEY"):
    raise pytest.UsageError("live E2B lifecycle acceptance requires E2B_API_KEY")

pytestmark = [
    pytest.mark.live_e2b,
    pytest.mark.skipif(not ENABLED, reason="explicit billable E2B opt-in required"),
]


async def _owned(metadata: dict[str, str]) -> list[str]:
    paginator = AsyncSandbox.list(query=SandboxQuery(metadata=metadata), limit=8)
    ids: list[str] = []
    while paginator.has_next:
        ids.extend(item.sandbox_id for item in await paginator.next_items())
    return ids


@pytest.mark.asyncio
async def test_online_task_finish_kill_confirms_exact_real_generation(monkeypatch) -> None:
    monkeypatch.delenv("TASK_SANDBOX_RETENTION_POLICY_JSON", raising=False)
    monkeypatch.delenv("AGENT_SERVER_TEMPLATE_MANIFEST", raising=False)
    api = FakeApi()
    repository = SandboxStoreRepository(InMemoryStore())
    created: list[AsyncSandbox] = []
    correlations: list[dict[str, str]] = []

    async def create(**kwargs):
        assert kwargs["template"] is None
        assert kwargs["secure"] is True
        assert kwargs["allow_internet_access"] is True
        assert "envs" not in kwargs
        correlations.append(dict(kwargs["metadata"]))
        # Keep test-owned hosted resources bounded if the test process dies.
        remote = await AsyncSandbox.create(**{**kwargs, "timeout": 300})
        created.append(remote)
        return remote

    lifecycle = ProjectSandboxLifecycle(
        repository=repository,
        has_e2b_credential=True,
        create_sandbox=create,
    )
    try:
        session = await ProjectExecutionSession.open_task(
            api=api,
            lifecycle=lifecycle,
            synchronizer=FakeSynchronizer(result()),
            project_id=api.project_id,
            thread_id=api.thread_id,
            run_id=uuid4(),
            workspace_binding_version=1,
            network_mode="online",
            permission_profile_revision=7,
        )
        remote = session.managed.sandbox
        assert await remote.is_running()
        probe = await remote.commands.run("python -c \"print('live')\"")
        assert probe.stdout.strip() == "live"

        async with session:
            await session.finish(has_mutations=False, keep_alive=True)

        record = await repository.get(api.project_id, api.thread_id)
        assert record is not None and record.state == "disposed"
        assert not await remote.is_running()
        assert await _owned(correlations[0]) == []
    finally:
        for remote in created:
            try:
                if await remote.is_running():
                    await remote.kill()
            except SandboxNotFoundException:
                pass
        for metadata in correlations:
            for sandbox_id in await _owned(metadata):
                await AsyncSandbox.kill(sandbox_id)
            assert await _owned(metadata) == []


@pytest.mark.asyncio
async def test_legacy_cleanup_without_policy_kills_exact_real_generation(monkeypatch) -> None:
    monkeypatch.delenv("TASK_SANDBOX_RETENTION_POLICY_JSON", raising=False)
    correlation_id = uuid4()
    metadata = creation_metadata(correlation_id)
    remote: AsyncSandbox | None = None
    try:
        remote = await AsyncSandbox.create(
            secure=True,
            allow_internet_access=False,
            timeout=300,
            metadata=metadata,
            envs={},
        )
        project_id, thread_id, lease_id = uuid4(), uuid4(), uuid4()
        store = InMemoryStore()
        await store.aput(
            SANDBOX_MAPPING_NAMESPACE,
            legacy_sandbox_mapping_key(project_id),
            {
                "schemaVersion": 2,
                "projectId": str(project_id),
                "workspaceBindingVersion": 1,
                "generation": 2,
                "creationCorrelationId": str(correlation_id),
                "sandboxId": remote.sandbox_id,
                "networkMode": "offline",
                "permissionProfileRevision": 1,
                "state": "cleanup_required",
                "leaseId": str(lease_id),
                "threadId": str(thread_id),
                "updatedAt": "2026-09-20T00:00:00Z",
            },
            index=False,
        )
        repository = SandboxStoreRepository(store)
        record = await repository.get_legacy_for_migration(project_id)
        assert record is not None
        api = ReconcilerFakeApi()
        api.statuses[lease_id] = _status(record, "completed")
        threads = FakeThreads()
        threads.states[thread_id] = ThreadLifecycleState(
            thread_id=thread_id, status="idle", draft_reference=None
        )
        reconciler = TaskSandboxReconciler(
            api=api,
            repository=repository,
            lifecycle=ProjectSandboxLifecycle(
                repository=repository,
                has_e2b_credential=True,
            ),
            threads=threads,
            policy=None,
            now=lambda: datetime.now(UTC),
        )

        summary = await reconciler.reconcile_once()

        assert summary.disposed == 1 and summary.failed == 0
        assert not await remote.is_running()
        assert await _owned(metadata) == []
    finally:
        if remote is not None:
            try:
                if await remote.is_running():
                    await remote.kill()
            except SandboxNotFoundException:
                pass
        for sandbox_id in await _owned(metadata):
            await AsyncSandbox.kill(sandbox_id)
        assert await _owned(metadata) == []
