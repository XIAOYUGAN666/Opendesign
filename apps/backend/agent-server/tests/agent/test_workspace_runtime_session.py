from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from app.workspace_runtime.sandbox.lifecycle import WorkspaceSandboxLifecycleError
from app.workspace_runtime.sandbox.repository import SandboxGenerationRecord
from app.workspace_runtime.session import (
    WorkspaceExecutionSession,
    WorkspaceExecutionSessionError,
    WorkspaceLease,
    WorkspaceSnapshot,
)
from app.workspace_runtime.types import WorkspaceRuntimeClientError
from app.workspace_runtime.filesystem.manifest import WorkspaceManifestOperation
from app.workspace_runtime.filesystem.sync import CollectedWorkspaceResult
from app.workspace_runtime.filesystem.sync import WorkspaceTaskPage
from app.workspace_runtime.workspace_draft import DraftReference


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
            schemaVersion=3,
            workspaceId=uuid4(),
            threadId=uuid4(),
            workspaceBindingVersion=1,
            generation=1,
            creationCorrelationId=uuid4(),
            sandboxId="private-id",
            networkMode=network_mode,
            permissionProfileRevision=7,
            templateId="workspace-tools-v1",
            templateFingerprint="e" * 64,
            lastActivityAt="2026-09-11T00:00:00+00:00",
            state="active",
            leaseId=uuid4(),
            updatedAt="2026-09-11T00:00:00+00:00",
        )
        self.kill_error = kill_error
        self.create_calls = 0
        self.kill_calls: list[SandboxGenerationRecord] = []
        self.connect_calls: list[SandboxGenerationRecord] = []
        self.interrupt_calls: list[SandboxGenerationRecord] = []
        self.acquire_calls: list[dict[str, object]] = []
        self.idle_calls: list[SandboxGenerationRecord] = []

    async def acquire(self, **kwargs: object) -> FakeManagedSandbox:
        self.acquire_calls.append(kwargs)
        self.record = self.record.model_copy(
            update={
                "workspace_id": kwargs["workspace_id"],
                "thread_id": kwargs["thread_id"],
                "workspace_binding_version": kwargs["workspace_binding_version"],
                "lease_id": kwargs["lease_id"],
                "network_mode": kwargs["network_mode"],
                "permission_profile_revision": kwargs["permission_profile_revision"],
                "state": "active",
            }
        )
        return FakeManagedSandbox(self.record)

    async def mark_idle(self, record: SandboxGenerationRecord) -> SandboxGenerationRecord:
        self.idle_calls.append(record)
        return record.model_copy(update={"state": "idle", "lease_id": None})

    async def create(self, **kwargs: object) -> FakeManagedSandbox:
        self.create_calls += 1
        assert kwargs["network_mode"] == self.record.network_mode
        assert kwargs["permission_profile_revision"] == self.record.permission_profile_revision
        return FakeManagedSandbox(self.record)

    async def kill(self, record: SandboxGenerationRecord) -> SandboxGenerationRecord:
        self.kill_calls.append(record)
        if self.kill_error is not None:
            raise WorkspaceSandboxLifecycleError(self.kill_error)
        return record.model_copy(update={"state": "disposed", "sandbox_id": None, "lease_id": None})

    async def mark_interrupted(self, record: SandboxGenerationRecord) -> SandboxGenerationRecord:
        self.interrupt_calls.append(record)
        return record.model_copy(update={"state": "idle"})

    async def connect(
        self,
        record: SandboxGenerationRecord,
        **kwargs: object,
    ) -> FakeManagedSandbox:
        self.connect_calls.append(record)
        assert kwargs["expected_network_mode"] == record.network_mode
        assert kwargs["expected_profile_revision"] == record.permission_profile_revision
        if self.kill_error is not None:
            raise WorkspaceSandboxLifecycleError(self.kill_error)
        return FakeManagedSandbox(record)


class FakeSynchronizer:
    def __init__(self, result: CollectedWorkspaceResult) -> None:
        self.result = result
        self.seed_calls = 0
        self.collect_calls = 0
        self.prepare_task_calls: list[dict[str, object]] = []

    async def seed(self, **_kwargs: object) -> object:
        self.seed_calls += 1
        return object()

    async def prepare_task(self, **kwargs: object) -> object:
        self.prepare_task_calls.append(kwargs)
        return object()

    async def collect_result(self, **_kwargs: object) -> CollectedWorkspaceResult:
        self.collect_calls += 1
        return self.result


class FakeApi:
    def __init__(
        self, *, apply_error: str | None = None, heartbeat_error_after: int | None = None
    ) -> None:
        self.workspace_id = uuid4()
        self.thread_id = uuid4()
        self.lease = WorkspaceLease(
            lease_id=uuid4(),
            workspace_id=self.workspace_id,
            thread_id=self.thread_id,
            workspace_binding_version=1,
            state="preparing",
        )
        self.snapshot = WorkspaceSnapshot(snapshot_id=uuid4())
        self.apply_error = apply_error
        self.heartbeat_error_after = heartbeat_error_after
        self.calls: list[str] = []
        self.uploads: list[tuple[UUID, UUID, bytes]] = []
        self.task_id = uuid4()
        self.task = SimpleNamespace(
            task_id=self.task_id,
            workspace_id=self.workspace_id,
            thread_id=self.thread_id,
            workspace_binding_version=1,
            base_snapshot_id=uuid4(),
            overlay_version=0,
        )
        self.task_commit_state: str | None = "applied"
        self.commit_requests: list[dict[str, object]] = []
        self.stage_requests: list[dict[str, object]] = []
        self.acquire_requests: list[dict[str, object]] = []

    async def acquire_workspace_run_lease(self, **_kwargs: object) -> WorkspaceLease:
        self.calls.append("acquire")
        self.acquire_requests.append(_kwargs)
        return self.lease

    async def capture_workspace_snapshot(self, _lease_id: UUID) -> WorkspaceSnapshot:
        self.calls.append("snapshot")
        return self.snapshot

    async def open_workspace_task(self, **_kwargs: object) -> object:
        self.calls.append("task-open")
        return self.task

    async def get_workspace_task_draft(self, _reference: DraftReference) -> None:
        self.calls.append("draft-verify")

    async def refresh_workspace_task(self, task_id: UUID, **_kwargs: object) -> object:
        assert task_id == self.task_id
        self.calls.append("task-refresh")
        return self.task

    async def list_workspace_task_entries(
        self, task_id: UUID, cursor: int | None
    ) -> WorkspaceTaskPage:
        assert task_id == self.task_id
        self.calls.append("task-entries")
        return WorkspaceTaskPage(task_id, 0, (), None)

    async def read_workspace_task_entry(self, _task_id: UUID, _entry_id: UUID) -> bytes:
        raise AssertionError("empty Task manifest must not read files")

    async def list_snapshot_entries(self, *_args: object) -> object:
        return SimpleNamespace(entries=(), next_cursor=None)

    async def heartbeat_workspace_run_lease(self, _lease_id: UUID, **_kwargs: object) -> None:
        self.calls.append("heartbeat")
        if (
            self.heartbeat_error_after is not None
            and self.calls.count("heartbeat") > self.heartbeat_error_after
        ):
            raise WorkspaceExecutionSessionError("API_SERVER_UNAVAILABLE")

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
            raise WorkspaceExecutionSessionError(self.apply_error)

    async def stage_workspace_task_overlay(
        self, _task_id: UUID, *, lease_id: UUID, **kwargs: object
    ):
        self.calls.append("task-stage")
        self.stage_requests.append({"lease_id": lease_id, **kwargs})
        operation = kwargs["operations"][0]
        return uuid4(), {
            operation.client_operation_id: (uuid4(), True)
        }

    async def upload_workspace_task_overlay_content(
        self, _task_id: UUID, stage_id: UUID, operation_id: UUID, content: bytes
    ) -> None:
        self.calls.append("task-upload")
        self.uploads.append((stage_id, operation_id, content))

    async def seal_workspace_task_overlay(self, _task_id: UUID, _stage_id: UUID):
        self.calls.append("task-seal")
        return SimpleNamespace(overlay_version=1)

    async def commit_workspace_task(self, _task_id: UUID, **_kwargs: object) -> str | None:
        self.calls.append("task-commit")
        self.commit_requests.append(_kwargs)
        return self.task_commit_state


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
) -> WorkspaceExecutionSession:
    return await WorkspaceExecutionSession.open(
        api=api,
        lifecycle=lifecycle,
        synchronizer=synchronizer,
        workspace_id=api.workspace_id,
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
        workspace_id=api.lease.workspace_id,
        thread_id=api.lease.thread_id,
        workspace_binding_version=api.lease.workspace_binding_version,
        state="active",
    )
    lifecycle = FakeLifecycle()
    synchronizer = FakeSynchronizer(result())

    with pytest.raises(WorkspaceExecutionSessionError) as error:
        await open_session(api, lifecycle, synchronizer)

    assert error.value.category == "WORKSPACE_BUSY"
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
async def test_task_session_refreshes_task_and_commits_changed_files_to_overlay() -> None:
    api = FakeApi()
    lifecycle = FakeLifecycle()
    operation = WorkspaceManifestOperation(
        kind="add",
        relative_path="result.bin",
        baseline_sha256=None,
        result_sha256="a" * 64,
        result_size_bytes=6,
    )
    synchronizer = FakeSynchronizer(result(operation))
    session = await WorkspaceExecutionSession.open_task(
        api=api,
        lifecycle=lifecycle,
        synchronizer=synchronizer,
        workspace_id=api.workspace_id,
        thread_id=api.thread_id,
        run_id=uuid4(),
        workspace_binding_version=1,
        network_mode="offline",
        permission_profile_revision=7,
    )

    async with session:
        await session.finish(has_mutations=True, keep_alive=True)

    assert api.calls[:4] == ["task-open", "acquire", "task-refresh", "task-entries"]
    assert synchronizer.prepare_task_calls[0]["task_id"] == api.task_id
    assert api.calls[-4:] == ["task-stage", "task-upload", "task-seal", "task-commit"]
    assert api.uploads[0][2] == b"result"
    assert lifecycle.idle_calls
    assert lifecycle.kill_calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("has_mutations", [False, True])
async def test_online_task_finish_kills_after_settlement_despite_keep_alive(
    has_mutations: bool,
) -> None:
    api = FakeApi()
    lifecycle = FakeLifecycle(network_mode="online")
    operation = WorkspaceManifestOperation(
        kind="add",
        relative_path="result.bin",
        baseline_sha256=None,
        result_sha256="a" * 64,
        result_size_bytes=6,
    )
    synchronizer = FakeSynchronizer(result(operation) if has_mutations else result())
    session = await WorkspaceExecutionSession.open_task(
        api=api,
        lifecycle=lifecycle,
        synchronizer=synchronizer,
        workspace_id=api.workspace_id,
        thread_id=api.thread_id,
        run_id=uuid4(),
        workspace_binding_version=1,
        network_mode="online",
        permission_profile_revision=7,
    )

    async with session:
        await session.finish(has_mutations=has_mutations, keep_alive=True)

    assert api.calls[-1] == ("task-commit" if has_mutations else "complete")
    assert lifecycle.kill_calls == [lifecycle.record]
    assert lifecycle.idle_calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("network_mode", ["offline", "online"])
async def test_task_conflict_keeps_overlay_and_does_not_abort_lease(
    network_mode: str,
) -> None:
    api = FakeApi()
    api.task_commit_state = "conflicted"
    lifecycle = FakeLifecycle(network_mode=network_mode)
    operation = WorkspaceManifestOperation(
        kind="add",
        relative_path="result.bin",
        baseline_sha256=None,
        result_sha256="a" * 64,
        result_size_bytes=6,
    )
    session = await WorkspaceExecutionSession.open_task(
        api=api,
        lifecycle=lifecycle,
        synchronizer=FakeSynchronizer(result(operation)),
        workspace_id=api.workspace_id,
        thread_id=api.thread_id,
        run_id=uuid4(),
        workspace_binding_version=1,
        network_mode=network_mode,
        permission_profile_revision=7,
    )

    async with session:
        await session.finish(has_mutations=True, keep_alive=True)

    assert api.calls[-1] == "task-commit"
    assert "abort" not in api.calls
    assert bool(lifecycle.idle_calls) is (network_mode == "offline")
    assert bool(lifecycle.kill_calls) is (network_mode == "online")


@pytest.mark.asyncio
async def test_pending_approval_seals_task_overlay_before_interrupting_lease() -> None:
    api = FakeApi()
    lifecycle = FakeLifecycle()
    operation = WorkspaceManifestOperation(
        kind="add",
        relative_path="result.bin",
        baseline_sha256=None,
        result_sha256="a" * 64,
        result_size_bytes=6,
    )
    physical_run_id, logical_run_id = uuid4(), uuid4()
    assert physical_run_id != logical_run_id
    session = await WorkspaceExecutionSession.open_task(
        api=api,
        lifecycle=lifecycle,
        synchronizer=FakeSynchronizer(result(operation)),
        workspace_id=api.workspace_id,
        thread_id=api.thread_id,
        run_id=physical_run_id,
        logical_run_id=logical_run_id,
        workspace_binding_version=1,
        network_mode="offline",
        permission_profile_revision=7,
    )

    async with session:
        reference = await session.seal_pending_draft("approval-1")

    assert isinstance(reference, DraftReference)
    assert reference.task_id == api.task_id
    assert reference.overlay_version == 1
    assert reference.interrupt_id == "approval-1"
    assert api.acquire_requests[0]["run_id"] == physical_run_id
    assert reference.logical_run_id == logical_run_id
    assert api.stage_requests[0]["logical_run_id"] == logical_run_id
    assert api.stage_requests[0].get("lease_id") == api.lease.lease_id
    assert api.calls[-4:] == ["task-stage", "task-upload", "task-seal", "interrupt"]
    assert "task-commit" not in api.calls
    assert lifecycle.interrupt_calls
    assert lifecycle.kill_calls == []


@pytest.mark.asyncio
async def test_resumed_draft_is_committed_even_without_new_local_changes() -> None:
    api = FakeApi()
    api.task.overlay_version = 1
    lifecycle = FakeLifecycle()
    reference = DraftReference(
        task_id=api.task_id,
        overlay_version=1,
        logical_run_id=uuid4(),
        interrupt_id="approval-1",
    )
    session = await WorkspaceExecutionSession.open_task(
        api=api,
        lifecycle=lifecycle,
        synchronizer=FakeSynchronizer(result()),
        workspace_id=api.workspace_id,
        thread_id=api.thread_id,
        run_id=uuid4(),
        logical_run_id=reference.logical_run_id,
        draft_reference=reference,
        workspace_binding_version=1,
        network_mode="offline",
        permission_profile_revision=7,
    )

    async with session:
        await session.finish(has_mutations=False, keep_alive=True)

    assert api.calls[-1] == "task-commit"
    assert api.commit_requests[0]["draft_reference"] == reference


@pytest.mark.asyncio
async def test_draft_only_approval_resume_commits_without_opening_a_sandbox() -> None:
    api = FakeApi()
    api.task.overlay_version = 1
    reference = DraftReference(
        task_id=api.task_id,
        overlay_version=1,
        logical_run_id=uuid4(),
        interrupt_id="approval-1",
    )

    await WorkspaceExecutionSession.commit_pending_draft(
        api=api,
        reference=reference,
        workspace_id=api.workspace_id,
        thread_id=api.thread_id,
        run_id=uuid4(),
        workspace_binding_version=1,
    )

    assert api.calls == [
        "draft-verify",
        "task-open",
        "acquire",
        "task-refresh",
        "heartbeat",
        "task-commit",
    ]
    assert api.commit_requests[0]["draft_reference"] == reference


@pytest.mark.asyncio
async def test_session_timing_covers_snapshot_create_seed_terminal_and_cleanup() -> None:
    api = FakeApi()
    lifecycle = FakeLifecycle()
    session = await open_session(api, lifecycle, FakeSynchronizer(result()))

    async with session:
        session.timing.mark("first_file_tool")
        session.timing.mark("last_model_output")
        await session.finish(has_mutations=False)

    summary = session.timing.summary()
    assert "run_admitted_to_first_file_tool_ms" in summary
    assert "api_snapshot_ms" in summary
    assert "sandbox_create_ms" in summary
    assert "workspace_seed_ms" in summary
    assert "run_terminal_ms" in summary
    assert "sandbox_kill_ms" in summary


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
    from app.workspace_runtime.sandbox.repository import SandboxStoreRepository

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
            "workspace_id": api.workspace_id,
            "thread_id": api.thread_id,
                "state": "active",
            "workspace_binding_version": 1,
            "network_mode": "offline",
            "permission_profile_revision": 7,
        }
    )
    await repo._put(record)

    # Session on the same thread: reuses running sandbox
    session = await open_session(api, lifecycle, synchronizer)
    assert lifecycle.create_calls == 0  # Reused via connect, no create call
    assert synchronizer.seed_calls == 1  # Warm workspaces are manifest-synchronized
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

    with pytest.raises(WorkspaceExecutionSessionError) as error:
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
            raise WorkspaceRuntimeClientError("WORKSPACE_SYNC_CONFLICT")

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

    with pytest.raises(WorkspaceExecutionSessionError) as error:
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
            "workspace_id": api.workspace_id,
            "thread_id": api.thread_id,
            "lease_id": api.lease.lease_id,
                "state": "idle",
        }
    )

    session = await WorkspaceExecutionSession.reconnect(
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
            "workspace_id": api.workspace_id,
            "thread_id": api.thread_id,
            "lease_id": api.lease.lease_id,
                "state": "idle",
        }
    )

    with pytest.raises(WorkspaceExecutionSessionError) as error:
        await WorkspaceExecutionSession.reconnect(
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

    with pytest.raises(WorkspaceExecutionSessionError) as error:
        async with session:
            raise RuntimeError("model failed")

    assert error.value.category == "SANDBOX_CLEANUP_REQUIRED"
    assert "private-id" not in str(error.value)


@pytest.mark.asyncio
async def test_heartbeat_failure_aborts_and_kills_before_finish_can_report_success() -> None:
    api = FakeApi(heartbeat_error_after=1)
    lifecycle = FakeLifecycle()
    session = await WorkspaceExecutionSession.open(
        api=api,
        lifecycle=lifecycle,
        synchronizer=FakeSynchronizer(result()),
        workspace_id=api.workspace_id,
        thread_id=api.thread_id,
        run_id=uuid4(),
        workspace_binding_version=1,
        network_mode="offline",
        permission_profile_revision=7,
        heartbeat_interval_seconds=0.001,
    )

    async with session:
        await session.wait_for_heartbeat_failure(timeout_seconds=0.2)
        with pytest.raises(WorkspaceExecutionSessionError) as error:
            await session.finish()

    assert error.value.category == "API_SERVER_UNAVAILABLE"
    assert "abort" in api.calls
    assert lifecycle.kill_calls == [lifecycle.record]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case",
    [
        "exact",
        "wrong-generation",
        "missing-generation",
        "wrong-lease",
        "identity-unknown",
        "kill-fails",
    ],
)
async def test_end_settlement_requires_exact_environment_identity_and_confirmed_cleanup(
    monkeypatch, case
):
    """Owner boundary simulation; this does not contact or prove live E2B."""
    import os

    import app.workspace_runtime.api_server_client as api_module
    import app.workspace_runtime.sandbox.lifecycle as lifecycle_module
    import httpx
    import langgraph_sdk
    from app.agent.approval_state import PendingApprovalSnapshot
    from app.workspace_runtime.api_server_client import ApiServerWorkspaceClient
    from app.workspace_runtime.environment import load_workspace_control_environment

    from tests.agent.test_approval_resume_boundary import effective

    thread = uuid4()
    context = effective(thread)
    reference = DraftReference(
        task_id=uuid4(),
        logical_run_id=context.logical_run_id,
        interrupt_id="end-draft",
        overlay_version=1,
    )
    context = context.model_copy(
        update={"workspace_task_id": reference.task_id, "workspace_overlay_version": 1}
    )
    lifecycle = FakeLifecycle(
        kill_error="SANDBOX_CLEANUP_REQUIRED" if case == "kill-fails" else None
    )
    record = lifecycle.record.model_copy(
        update={
            "workspace_id": context.workspace_id,
            "thread_id": thread,
            "workspace_binding_version": 1,
            "generation": context.sandbox_generation,
            "lease_id": context.workspace_run_lease_id,
            "permission_profile_revision": 1,
            "state": "idle",
        }
    )
    if case == "wrong-generation":
        record = record.model_copy(update={"generation": 2})
    if case == "wrong-lease":
        record = record.model_copy(update={"lease_id": uuid4()})
    if case == "missing-generation":
        context = context.model_copy(update={"sandbox_generation": None})
    pending = PendingApprovalSnapshot(thread, context, (), reference)
    verified, abandoned = [], []

    async def verify(current):
        verified.append(current)
        return case != "identity-unknown"

    lifecycle.verify_provider_identity = verify
    monkeypatch.setattr(
        lifecycle_module, "WorkspaceSandboxLifecycle", lambda **kwargs: lifecycle
    )
    for key, value in {
        "AGENT_SERVER_URL": "http://127.0.0.1:8123",
        "AGENT_SERVER_RUNTIME_TOKEN": "isolated-runtime",
        "API_SERVER_URL": "http://127.0.0.1:8124",
        "API_SERVER_AGENT_TOKEN": "isolated-api",
    }.items():
        monkeypatch.setenv(key, value)

    async def api_handler(request):
        if request.url.path.endswith("/unresolved"):
            return httpx.Response(200, json=[])
        assert (
            request.url.path
            == f"/api/internal/v1/workspace-tasks/{reference.task_id}/drafts/abandon"
        )
        abandoned.append(request)
        return httpx.Response(
            200,
            json={
                **reference.storage_value(),
                "state": "abandoned",
                "cleanupComplete": True,
            },
        )

    api = ApiServerWorkspaceClient(
        load_workspace_control_environment(os.environ),
        transport=httpx.MockTransport(api_handler),
    )
    monkeypatch.setattr(api_module, "ApiServerWorkspaceClient", lambda environment: api)

    async def store_handler(request):
        assert request.method == "GET" and request.url.path == "/store/items"
        return httpx.Response(200, json={"value": record.storage_value()})

    from langgraph_sdk.client import LangGraphClient
    def client(**kwargs):
        return LangGraphClient(httpx.AsyncClient(base_url=kwargs['url'], headers=kwargs['headers'], transport=httpx.MockTransport(store_handler)))
    monkeypatch.setattr(langgraph_sdk, 'get_client', client)
    if case == 'kill-fails':
        with pytest.raises(WorkspaceSandboxLifecycleError): await WorkspaceExecutionSession.abandon_pending_draft(pending)
        assert len(lifecycle.kill_calls) == 1 and not abandoned
    else:
        assert await WorkspaceExecutionSession.abandon_pending_draft(pending) is (case=='exact')
        assert len(lifecycle.kill_calls) == (1 if case=='exact' else 0)
        assert len(abandoned) == (1 if case=='exact' else 0)
    assert len(verified) == (1 if case in {'exact','identity-unknown','kill-fails'} else 0)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case",
    [
        "exact",
        "prior-overlay",
        "already-aborted",
        "lost-abort-response",
        "abort-no-ack",
        "wrong-workspace",
        "wrong-thread",
        "wrong-logical",
        "wrong-binding",
        "wrong-generation",
        "wrong-lease",
        "missing-lease",
        "completed",
        "unsafe-changeset",
    ],
)
async def test_end_without_a_draft_settles_only_the_exact_frozen_lease(
    monkeypatch, case
):
    """Real typed HTTP client/SDK store transport; lifecycle is simulated, not E2B."""
    import os

    import app.workspace_runtime.api_server_client as api_module
    import app.workspace_runtime.sandbox.lifecycle as lifecycle_module
    import httpx
    import langgraph_sdk
    from app.agent.approval_state import PendingApprovalSnapshot
    from app.workspace_runtime.api_server_client import ApiServerWorkspaceClient
    from app.workspace_runtime.environment import load_workspace_control_environment
    from langgraph_sdk.client import LangGraphClient

    from tests.agent.test_approval_resume_boundary import effective

    thread = uuid4()
    context = effective(thread).model_copy(
        update={
            "workspace_task_id": uuid4(),
            "workspace_overlay_version": 7 if case == "prior-overlay" else 0,
        }
    )
    original_lease = context.workspace_run_lease_id
    lifecycle = FakeLifecycle()
    record = lifecycle.record.model_copy(
        update={
            "workspace_id": context.workspace_id,
            "thread_id": thread,
            "workspace_binding_version": 1,
            "permission_profile_revision": 1,
            "lease_id": original_lease,
            "state": "idle",
        }
    )

    async def verify(current):
        return True

    async def kill(current):
        nonlocal record
        lifecycle.kill_calls.append(current)
        record = current.model_copy(
            update={"state": "disposed", "sandbox_id": None, "lease_id": None}
        )
        return record

    lifecycle.verify_provider_identity, lifecycle.kill = verify, kill
    monkeypatch.setattr(
        lifecycle_module, "WorkspaceSandboxLifecycle", lambda **kwargs: lifecycle
    )
    for key, value in {
        "AGENT_SERVER_URL": "http://127.0.0.1:8123",
        "AGENT_SERVER_RUNTIME_TOKEN": "isolated-runtime",
        "API_SERVER_URL": "http://127.0.0.1:8124",
        "API_SERVER_AGENT_TOKEN": "isolated-api",
    }.items():
        monkeypatch.setenv(key, value)
    lease = {
        "schemaVersion": 1,
        "leaseId": str(original_lease),
        "workspaceId": str(context.workspace_id),
        "threadId": str(thread),
        "runId": str(context.logical_run_id),
        "workspaceBindingVersion": 1,
        "workspaceRevision": 1,
        "syncPolicyVersion": 1,
        "state": "interrupted",
        "heartbeatDeadline": None,
        "sandboxGeneration": 1,
    }
    for corruption, key in [
        ("wrong-workspace", "workspaceId"),
        ("wrong-thread", "threadId"),
        ("wrong-logical", "runId"),
        ("wrong-lease", "leaseId"),
    ]:
        if case == corruption:
            lease[key] = str(uuid4())
    if case == "wrong-binding":
        lease["workspaceBindingVersion"] = 2
    if case == "wrong-generation":
        lease["sandboxGeneration"] = 2
    if case == "missing-lease":
        context = context.model_copy(update={"workspace_run_lease_id": None})
    if case in {"already-aborted", "completed"}:
        lease["state"] = "aborted" if case == "already-aborted" else "completed"
    calls = []

    async def api_handler(request):
        calls.append((request.method, request.url.path))
        if request.url.path.endswith("/unresolved"):
            if lease["state"] in {"aborted", "completed"}:
                return httpx.Response(200, json=[])
            return httpx.Response(
                200,
                json=[
                    {
                        key: lease[key]
                        for key in [
                            "schemaVersion",
                            "leaseId",
                            "workspaceId",
                            "threadId",
                            "workspaceBindingVersion",
                            "state",
                            "heartbeatDeadline",
                            "sandboxGeneration",
                        ]
                    }
                    | {
                        "snapshotId": None,
                        "changeSetId": str(uuid4())
                        if case == "unsafe-changeset"
                        else None,
                        "changeSetState": "ready"
                        if case == "unsafe-changeset"
                        else None,
                    }
                ],
            )
        if request.method == "POST":
            assert (
                request.url.path
                == f"/api/internal/v1/workspace-run-leases/{original_lease}/abort"
            )
            if case != "abort-no-ack":
                lease["state"] = "aborted"
            if case == "lost-abort-response":
                raise httpx.ReadTimeout("lost exact abort response")
        else:
            assert (
                request.url.path
                == f"/api/internal/v1/workspace-run-leases/{original_lease}"
            )
        return httpx.Response(200, json=lease)

    api = ApiServerWorkspaceClient(
        load_workspace_control_environment(os.environ),
        transport=httpx.MockTransport(api_handler),
    )
    monkeypatch.setattr(api_module, "ApiServerWorkspaceClient", lambda environment: api)

    async def store_handler(request):
        return httpx.Response(200, json={"value": record.storage_value()})

    monkeypatch.setattr(
        langgraph_sdk,
        "get_client",
        lambda **kwargs: LangGraphClient(
            httpx.AsyncClient(
                base_url=kwargs["url"],
                headers=kwargs["headers"],
                transport=httpx.MockTransport(store_handler),
            )
        ),
    )
    pending = PendingApprovalSnapshot(thread, context, ())
    if case in {
        "lost-abort-response",
        "wrong-lease",
        "wrong-workspace",
        "wrong-thread",
    }:
        with pytest.raises(WorkspaceRuntimeClientError):
            await WorkspaceExecutionSession.abandon_pending_draft(pending)
        if case == "lost-abort-response":
            assert (
                await WorkspaceExecutionSession.abandon_pending_draft(pending) is True
            )
            assert sum(method == "POST" for method, path in calls) == 1
            assert len(lifecycle.kill_calls) == 1
    else:
        assert await WorkspaceExecutionSession.abandon_pending_draft(pending) is (
            case in {"exact", "prior-overlay", "already-aborted"}
        )
    assert all("/workspace-tasks/" not in path for method, path in calls), (
        "no draft cannot authorize deleting a cumulative task overlay"
    )
    if case in {
        "completed",
        "wrong-workspace",
        "wrong-thread",
        "wrong-logical",
        "wrong-binding",
        "wrong-generation",
        "missing-lease",
        "unsafe-changeset",
    }:
        assert all(method != "POST" for method, path in calls)
