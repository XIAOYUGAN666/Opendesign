from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from app.project_runtime.sandbox.lifecycle import ProjectSandboxLifecycleError
from app.project_runtime.sandbox.repository import SandboxGenerationRecord
from app.project_runtime.session import (
    ProjectExecutionSession,
    ProjectExecutionSessionError,
    WorkspaceLease,
    WorkspaceSnapshot,
)
from app.project_runtime.types import ProjectRuntimeClientError
from app.project_runtime.workspace.manifest import WorkspaceManifestOperation
from app.project_runtime.workspace.sync import CollectedWorkspaceResult


@dataclass
class FakeManagedSandbox:
    record: SandboxGenerationRecord
    sandbox: object = object()
    backend: object = object()


class FakeLifecycle:
    def __init__(
        self, *, kill_error: str | None = None, network_mode: str = "offline"
    ) -> None:
        self.record = SandboxGenerationRecord(
            schemaVersion=2,
            projectId=uuid4(),
            workspaceBindingVersion=1,
            generation=1,
            creationCorrelationId=uuid4(),
            sandboxId="private-id",
            networkMode=network_mode,
            permissionProfileRevision=7,
            state="running",
            leaseId=uuid4(),
            threadId=uuid4(),
            updatedAt="2026-09-11T00:00:00+00:00",
        )
        self.kill_error = kill_error
        self.create_calls = 0
        self.kill_calls: list[SandboxGenerationRecord] = []
        self.connect_calls: list[SandboxGenerationRecord] = []
        self.interrupt_calls: list[SandboxGenerationRecord] = []

    async def create(self, **kwargs: object) -> FakeManagedSandbox:
        self.create_calls += 1
        assert kwargs["network_mode"] == self.record.network_mode
        assert kwargs["permission_profile_revision"] == self.record.permission_profile_revision
        return FakeManagedSandbox(self.record)

    async def kill(self, record: SandboxGenerationRecord) -> SandboxGenerationRecord:
        self.kill_calls.append(record)
        if self.kill_error is not None:
            raise ProjectSandboxLifecycleError(self.kill_error)
        return record.model_copy(update={"state": "killed"})

    async def mark_interrupted(self, record: SandboxGenerationRecord) -> SandboxGenerationRecord:
        self.interrupt_calls.append(record)
        return record.model_copy(update={"state": "interrupted"})

    async def connect(
        self,
        record: SandboxGenerationRecord,
        **kwargs: object,
    ) -> FakeManagedSandbox:
        self.connect_calls.append(record)
        assert kwargs["expected_network_mode"] == record.network_mode
        assert kwargs["expected_profile_revision"] == record.permission_profile_revision
        if self.kill_error is not None:
            raise ProjectSandboxLifecycleError(self.kill_error)
        return FakeManagedSandbox(record)


class FakeSynchronizer:
    def __init__(self, result: CollectedWorkspaceResult) -> None:
        self.result = result
        self.seed_calls = 0
        self.collect_calls = 0

    async def seed(self, **_kwargs: object) -> object:
        self.seed_calls += 1
        return object()

    async def collect_result(self, **_kwargs: object) -> CollectedWorkspaceResult:
        self.collect_calls += 1
        return self.result


class FakeApi:
    def __init__(
        self, *, apply_error: str | None = None, heartbeat_error_after: int | None = None
    ) -> None:
        self.project_id = uuid4()
        self.thread_id = uuid4()
        self.lease = WorkspaceLease(
            lease_id=uuid4(),
            project_id=self.project_id,
            thread_id=self.thread_id,
            workspace_binding_version=1,
            state="preparing",
        )
        self.snapshot = WorkspaceSnapshot(snapshot_id=uuid4())
        self.apply_error = apply_error
        self.heartbeat_error_after = heartbeat_error_after
        self.calls: list[str] = []
        self.uploads: list[tuple[UUID, UUID, bytes]] = []

    async def acquire_workspace_run_lease(self, **_kwargs: object) -> WorkspaceLease:
        self.calls.append("acquire")
        return self.lease

    async def capture_workspace_snapshot(self, _lease_id: UUID) -> WorkspaceSnapshot:
        self.calls.append("snapshot")
        return self.snapshot

    async def list_snapshot_entries(self, *_args: object) -> object:
        return SimpleNamespace(entries=(), next_cursor=None)

    async def heartbeat_workspace_run_lease(self, _lease_id: UUID, **_kwargs: object) -> None:
        self.calls.append("heartbeat")
        if (
            self.heartbeat_error_after is not None
            and self.calls.count("heartbeat") > self.heartbeat_error_after
        ):
            raise ProjectExecutionSessionError("API_SERVER_UNAVAILABLE")

    async def complete_workspace_run_lease(self, _lease_id: UUID) -> None:
        self.calls.append("complete")

    async def interrupt_workspace_run_lease(self, _lease_id: UUID) -> None:
        self.calls.append("interrupt")

    async def abort_workspace_run_lease(self, _lease_id: UUID) -> None:
        self.calls.append("abort")

    async def stage_workspace_changeset(
        self, _lease_id: UUID, **_kwargs: object
    ) -> tuple[UUID, dict[UUID, UUID]]:
        self.calls.append("stage")
        client_id = _kwargs["operations"][0].client_operation_id
        return uuid4(), {client_id: uuid4()}

    async def upload_workspace_changeset_content(
        self, changeset_id: UUID, operation_id: UUID, content: bytes
    ) -> None:
        self.calls.append("upload")
        self.uploads.append((changeset_id, operation_id, content))

    async def apply_workspace_changeset(self, _changeset_id: UUID) -> None:
        self.calls.append("apply")
        if self.apply_error is not None:
            raise ProjectExecutionSessionError(self.apply_error)


def result(*operations: WorkspaceManifestOperation) -> CollectedWorkspaceResult:
    contents = {
        operation.relative_path: b"" if operation.result_size_bytes == 0 else b"result"
        for operation in operations
        if operation.kind in {"add", "modify"}
    }
    return CollectedWorkspaceResult(operations=operations, content_by_path=contents)


async def open_session(
    api: FakeApi,
    lifecycle: FakeLifecycle,
    synchronizer: FakeSynchronizer,
    *,
    network_mode: str = "offline",
) -> ProjectExecutionSession:
    return await ProjectExecutionSession.open(
        api=api,
        lifecycle=lifecycle,
        synchronizer=synchronizer,
        project_id=api.project_id,
        thread_id=api.thread_id,
        run_id=uuid4(),
        workspace_binding_version=1,
        network_mode=network_mode,
        permission_profile_revision=7,
    )


@pytest.mark.asyncio
async def test_existing_active_lease_is_not_reopened_or_aborted() -> None:
    api = FakeApi()
    api.lease = api.lease.__class__(
        lease_id=api.lease.lease_id,
        project_id=api.lease.project_id,
        thread_id=api.lease.thread_id,
        workspace_binding_version=api.lease.workspace_binding_version,
        state="active",
    )
    lifecycle = FakeLifecycle()
    synchronizer = FakeSynchronizer(result())

    with pytest.raises(ProjectExecutionSessionError) as error:
        await open_session(api, lifecycle, synchronizer)

    assert error.value.category == "PROJECT_WORKSPACE_BUSY"
    assert api.calls == ["acquire"]
    assert lifecycle.create_calls == 0
    assert lifecycle.kill_calls == []
    assert synchronizer.seed_calls == 0


@pytest.mark.asyncio
async def test_normal_noop_completes_then_eagerly_kills_the_exact_generation() -> None:
    api = FakeApi()
    lifecycle = FakeLifecycle()
    session = await open_session(api, lifecycle, FakeSynchronizer(result()))

    async with session:
        await session.finish()

    assert api.calls == ["acquire", "snapshot", "heartbeat", "complete"]
    assert lifecycle.kill_calls == [lifecycle.record]


@pytest.mark.asyncio
async def test_finish_fast_path_skips_collect_result_and_preserves_sandbox() -> None:
    api = FakeApi()
    lifecycle = FakeLifecycle()
    synchronizer = FakeSynchronizer(result())
    session = await open_session(api, lifecycle, synchronizer)

    async with session:
        await session.finish(has_mutations=False, keep_alive=True)

    assert api.calls == ["acquire", "snapshot", "heartbeat", "complete"]
    assert synchronizer.collect_calls == 0
    assert lifecycle.kill_calls == []


@pytest.mark.asyncio
async def test_open_session_reuses_running_sandbox_in_same_thread() -> None:
    from app.project_runtime.sandbox.repository import SandboxStoreRepository

    class FakeStore:
        def __init__(self) -> None:
            self.data: dict[tuple[tuple[str, ...], str], object] = {}

        async def aget(self, namespace: tuple[str, ...], key: str) -> object:
            val = self.data.get((namespace, key))
            if val is None:
                return None
            from types import SimpleNamespace
            return SimpleNamespace(value=val)

        async def aput(
            self, namespace: tuple[str, ...], key: str, value: dict, index: object = None
        ) -> None:
            self.data[(namespace, key)] = value

    store = FakeStore()
    repo = SandboxStoreRepository(store)
    api = FakeApi()
    lifecycle = FakeLifecycle()
    lifecycle._repository = repo
    synchronizer = FakeSynchronizer(result())

    # Put a running record with same thread into repo
    record = lifecycle.record.model_copy(
        update={
            "project_id": api.project_id,
            "thread_id": api.thread_id,
            "state": "running",
            "workspace_binding_version": 1,
            "network_mode": "offline",
            "permission_profile_revision": 7,
        }
    )
    await repo._put(record)

    # Session on the same thread: reuses running sandbox
    session = await open_session(api, lifecycle, synchronizer)
    assert lifecycle.create_calls == 0  # Reused via connect, no create call
    assert synchronizer.seed_calls == 0  # No re-seeding needed
    assert len(lifecycle.connect_calls) == 1


@pytest.mark.asyncio
async def test_successful_result_stages_uploads_applies_once_and_kills() -> None:
    api = FakeApi()
    lifecycle = FakeLifecycle()
    operation = WorkspaceManifestOperation(
        kind="add",
        relative_path="result.bin",
        baseline_sha256=None,
        result_sha256="a" * 64,
        result_size_bytes=6,
    )
    session = await open_session(api, lifecycle, FakeSynchronizer(result(operation)))

    async with session:
        await session.finish()

    assert api.calls[-3:] == ["stage", "upload", "apply"]
    assert api.uploads[0][2] == b"result"
    assert lifecycle.kill_calls == [lifecycle.record]


@pytest.mark.asyncio
async def test_conflict_keeps_staged_result_but_kills_remote_generation() -> None:
    api = FakeApi(apply_error="WORKSPACE_SYNC_CONFLICT")
    lifecycle = FakeLifecycle()
    operation = WorkspaceManifestOperation(
        kind="add",
        relative_path="result.bin",
        baseline_sha256=None,
        result_sha256="a" * 64,
        result_size_bytes=6,
    )
    session = await open_session(api, lifecycle, FakeSynchronizer(result(operation)))

    with pytest.raises(ProjectExecutionSessionError) as error:
        async with session:
            await session.finish()

    assert error.value.category == "WORKSPACE_SYNC_CONFLICT"
    assert "abort" not in api.calls
    assert lifecycle.kill_calls == [lifecycle.record]


@pytest.mark.asyncio
async def test_api_reported_conflict_keeps_the_staged_lease_for_export_or_abandon() -> None:
    class ApiConflict(FakeApi):
        async def apply_workspace_changeset(self, _changeset_id: UUID) -> None:
            self.calls.append("apply")
            raise ProjectRuntimeClientError("WORKSPACE_SYNC_CONFLICT")

    api = ApiConflict()
    lifecycle = FakeLifecycle()
    operation = WorkspaceManifestOperation(
        kind="add",
        relative_path="result.bin",
        baseline_sha256=None,
        result_sha256="a" * 64,
        result_size_bytes=6,
    )
    session = await open_session(api, lifecycle, FakeSynchronizer(result(operation)))

    with pytest.raises(ProjectExecutionSessionError) as error:
        async with session:
            await session.finish()

    assert error.value.category == "WORKSPACE_SYNC_CONFLICT"
    assert "abort" not in api.calls
    assert lifecycle.kill_calls == [lifecycle.record]


@pytest.mark.asyncio
async def test_exception_and_cancellation_abort_then_kill() -> None:
    for thrown in (RuntimeError("model failed"), __import__("asyncio").CancelledError()):
        api = FakeApi()
        lifecycle = FakeLifecycle()
        session = await open_session(api, lifecycle, FakeSynchronizer(result()))
        with pytest.raises(BaseException):
            async with session:
                raise thrown
        assert "abort" in api.calls
        assert lifecycle.kill_calls == [lifecycle.record]


@pytest.mark.asyncio
async def test_clean_exit_without_finish_is_an_interrupt_and_preserves_generation() -> None:
    api = FakeApi()
    lifecycle = FakeLifecycle()
    session = await open_session(api, lifecycle, FakeSynchronizer(result()))

    async with session:
        pass

    assert "interrupt" in api.calls
    assert lifecycle.kill_calls == []
    assert lifecycle.interrupt_calls == [lifecycle.record]


@pytest.mark.asyncio
async def test_online_clean_exit_aborts_then_kills_instead_of_retaining_interrupted_work() -> None:
    api = FakeApi()
    lifecycle = FakeLifecycle(network_mode="online")
    session = await open_session(
        api, lifecycle, FakeSynchronizer(result()), network_mode="online"
    )

    async with session:
        pass

    assert "abort" in api.calls
    assert lifecycle.kill_calls == [lifecycle.record]
    assert lifecycle.interrupt_calls == []


@pytest.mark.asyncio
async def test_reconnect_only_uses_the_exact_interrupted_generation() -> None:
    api = FakeApi()
    lifecycle = FakeLifecycle()
    interrupted = lifecycle.record.model_copy(
        update={
            "project_id": api.project_id,
            "thread_id": api.thread_id,
            "lease_id": api.lease.lease_id,
            "state": "interrupted",
        }
    )

    session = await ProjectExecutionSession.reconnect(
        api=api,
        lifecycle=lifecycle,
        synchronizer=FakeSynchronizer(result()),
        lease=api.lease,
        snapshot=api.snapshot,
        record=interrupted,
        workspace_binding_version=1,
        expected_network_mode="offline",
        expected_profile_revision=7,
    )
    async with session:
        await session.finish()

    assert lifecycle.connect_calls == [interrupted]
    assert api.calls == ["heartbeat", "complete"]


@pytest.mark.asyncio
async def test_reconnect_rejects_a_lost_generation_without_creating_a_replacement() -> None:
    api = FakeApi()
    lifecycle = FakeLifecycle(kill_error="E2B_UNAVAILABLE")
    interrupted = lifecycle.record.model_copy(
        update={
            "project_id": api.project_id,
            "thread_id": api.thread_id,
            "lease_id": api.lease.lease_id,
            "state": "interrupted",
        }
    )

    with pytest.raises(ProjectExecutionSessionError) as error:
        await ProjectExecutionSession.reconnect(
            api=api,
            lifecycle=lifecycle,
            synchronizer=FakeSynchronizer(result()),
            lease=api.lease,
            snapshot=api.snapshot,
            record=interrupted,
            workspace_binding_version=1,
            expected_network_mode="offline",
            expected_profile_revision=7,
        )

    assert error.value.category == "SANDBOX_SESSION_LOST"
    assert lifecycle.connect_calls == [interrupted]
    assert "acquire" not in api.calls


@pytest.mark.asyncio
async def test_cleanup_failure_after_abort_has_only_a_safe_category() -> None:
    api = FakeApi()
    lifecycle = FakeLifecycle(kill_error="E2B_UNAVAILABLE")
    session = await open_session(api, lifecycle, FakeSynchronizer(result()))

    with pytest.raises(ProjectExecutionSessionError) as error:
        async with session:
            raise RuntimeError("model failed")

    assert error.value.category == "SANDBOX_CLEANUP_REQUIRED"
    assert "private-id" not in str(error.value)


@pytest.mark.asyncio
async def test_heartbeat_failure_aborts_and_kills_before_finish_can_report_success() -> None:
    api = FakeApi(heartbeat_error_after=1)
    lifecycle = FakeLifecycle()
    session = await ProjectExecutionSession.open(
        api=api,
        lifecycle=lifecycle,
        synchronizer=FakeSynchronizer(result()),
        project_id=api.project_id,
        thread_id=api.thread_id,
        run_id=uuid4(),
        workspace_binding_version=1,
        network_mode="offline",
        permission_profile_revision=7,
        heartbeat_interval_seconds=0.001,
    )

    async with session:
        await session.wait_for_heartbeat_failure(timeout_seconds=0.2)
        with pytest.raises(ProjectExecutionSessionError) as error:
            await session.finish()

    assert error.value.category == "API_SERVER_UNAVAILABLE"
    assert "abort" in api.calls
    assert lifecycle.kill_calls == [lifecycle.record]
