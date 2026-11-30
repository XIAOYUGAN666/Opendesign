from __future__ import annotations

import asyncio
import json
import os
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4
from zipfile import ZipFile

import httpx
import pytest
from langgraph.store.memory import InMemoryStore

from src.agent.workspace.session import WorkspaceExecutionSessionError
from tests.support.workspace_runtime_stack import (
    FakeE2BFactory,
    running_workspace_runtime_stack,
)


def _write_stable_bytes(path: Path, content: bytes) -> None:
    """Finish the fixture write before a separate API process snapshots it."""

    with path.open("wb") as output:
        output.write(content)
        output.flush()
        os.fsync(output.fileno())


def _workspace_revision(stack, workspace) -> int:
    response = httpx.post(
        f"{stack.api.url}/api/internal/v1/workspaces/{workspace.workspace_id}/workspace-run-leases",
        headers={"Authorization": f"Bearer {stack.api.agent_token}"},
        json={
            "threadId": str(uuid4()),
            "runId": str(uuid4()),
            "workspaceBindingVersion": workspace.workspace_binding_version,
        },
        timeout=5,
    )
    assert response.status_code == 201, response.text
    lease = response.json()
    snapshot = httpx.post(
        f"{stack.api.url}/api/internal/v1/workspace-run-leases/{lease['leaseId']}/snapshots",
        headers={"Authorization": f"Bearer {stack.api.agent_token}"},
        timeout=5,
    )
    assert snapshot.status_code == 201, snapshot.text
    aborted = httpx.post(
        f"{stack.api.url}/api/internal/v1/workspace-run-leases/{lease['leaseId']}/abort",
        headers={"Authorization": f"Bearer {stack.api.agent_token}"},
        timeout=5,
    )
    assert aborted.status_code == 200, aborted.text
    return int(lease["workspaceRevision"])


def _assert_safe_control_payload(
    stack, payload: object, *sensitive_values: str
) -> None:
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    forbidden = (
        str(stack.test_root),
        stack.api.agent_token,
        stack.api.public_token,
        stack.api.tauri_token,
        stack.runtime_token,
        *sensitive_values,
    )
    assert all(value not in encoded for value in forbidden)


async def _open_racing_sessions(stack, workspace, first_thread_id, second_thread_id):
    barrier = asyncio.Barrier(2)

    async def open_after_barrier(thread_id):
        await barrier.wait()
        return await stack.open_session(
            workspace=workspace,
            thread_id=thread_id,
            fake_e2b=FakeE2BFactory(owner_token=stack.owner_token),
            store=InMemoryStore(),
        )

    return await asyncio.gather(
        open_after_barrier(first_thread_id),
        open_after_barrier(second_thread_id),
        return_exceptions=True,
    )


@pytest.mark.asyncio
async def test_workspace_bound_run_allows_an_empty_managed_workspace(
    tmp_path: Path,
) -> None:
    with running_workspace_runtime_stack(tmp_path) as stack:
        workspace = stack.create_workspace()
        thread_id = stack.create_bound_thread(workspace)
        session = await stack.open_session(
            workspace=workspace,
            thread_id=thread_id,
            fake_e2b=FakeE2BFactory(),
            store=InMemoryStore(),
        )

        async with session:
            await session.finish()

        assert stack.readiness(workspace)["ready"] is True


@pytest.mark.asyncio
async def test_workspace_bound_run_seeds_a_snapshot_and_completes_without_local_changes(
    tmp_path: Path,
) -> None:
    with running_workspace_runtime_stack(tmp_path) as stack:
        workspace = stack.create_workspace()
        _write_stable_bytes(workspace.workspace_root / "input.txt", b"baseline input\n")
        thread_id = stack.create_bound_thread(workspace)
        fake_e2b = FakeE2BFactory()

        session = await stack.open_session(
            workspace=workspace,
            thread_id=thread_id,
            fake_e2b=fake_e2b,
            store=InMemoryStore(),
        )
        sandbox = session.managed.sandbox
        assert (
            await sandbox.files.read("/workspace/input.txt", format="bytes")
            == b"baseline input\n"
        )
        assert len(fake_e2b.create_calls) == 1
        create_call = dict(fake_e2b.create_calls[0])
        metadata = create_call.pop("metadata")
        assert create_call == {
            "template": "test-workspace-v1",
            "secure": True,
            "allow_internet_access": False,
            "timeout": 1800,
        }
        assert isinstance(metadata, dict)
        assert metadata["runtime-owner"] == "workspace-sandbox"
        UUID(metadata["creation-id"])

        async with session:
            await session.finish()

        assert (
            workspace.workspace_root / "input.txt"
        ).read_bytes() == b"baseline input\n"
        assert sandbox.kill_calls == 1
        assert stack.readiness(workspace)["ready"] is True
        assert _workspace_revision(stack, workspace) == 1


@pytest.mark.asyncio
async def test_workspace_bound_run_applies_modify_add_delete_once_with_exact_bytes(
    tmp_path: Path,
) -> None:
    with running_workspace_runtime_stack(tmp_path) as stack:
        workspace = stack.create_workspace()
        source = workspace.workspace_root / "source.txt"
        removed = workspace.workspace_root / "removed.txt"
        _write_stable_bytes(source, b"old source\n")
        _write_stable_bytes(removed, b"remove me\n")
        thread_id = stack.create_bound_thread(workspace)
        session = await stack.open_session(
            workspace=workspace,
            thread_id=thread_id,
            fake_e2b=FakeE2BFactory(),
            store=InMemoryStore(),
        )
        sandbox = session.managed.sandbox

        async with session:
            await sandbox.files.write("/workspace/source.txt", b"new source\n")
            await sandbox.files.write("/workspace/output.bin", b"\x00\xff\x10\x80")
            await sandbox.files.remove("/workspace/removed.txt")
            await session.finish()

        assert source.read_bytes() == b"new source\n"
        assert (
            workspace.workspace_root / "output.bin"
        ).read_bytes() == b"\x00\xff\x10\x80"
        assert not removed.exists()
        assert session.managed.sandbox.kill_calls == 1
        assert stack.readiness(workspace)["ready"] is True
        assert _workspace_revision(stack, workspace) == 2


@pytest.mark.asyncio
async def test_two_workspaces_execute_concurrently_without_sharing_leases_or_generations(
    tmp_path: Path,
) -> None:
    with running_workspace_runtime_stack(tmp_path) as stack:
        first = stack.create_workspace(name="Concurrent first")
        second = stack.create_workspace(name="Concurrent second")
        first_source = first.workspace_root / "source.txt"
        second_source = second.workspace_root / "source.txt"
        _write_stable_bytes(first_source, b"first baseline\n")
        _write_stable_bytes(second_source, b"second baseline\n")
        first_thread_id = stack.create_bound_thread(first)
        second_thread_id = stack.create_bound_thread(second)

        first_opened, second_opened = await asyncio.gather(
            stack.open_session_resources(workspace=first, thread_id=first_thread_id),
            stack.open_session_resources(workspace=second, thread_id=second_thread_id),
        )

        assert (
            first_opened.session.lease.lease_id != second_opened.session.lease.lease_id
        )
        assert (
            first_opened.session.managed.record.sandbox_id.get_secret_value()
            != second_opened.session.managed.record.sandbox_id.get_secret_value()
        )
        assert (
            first_opened.session.managed.record.workspace_id,
            first_opened.session.managed.record.thread_id,
        ) == (first.workspace_id, first_thread_id)
        assert (
            second_opened.session.managed.record.workspace_id,
            second_opened.session.managed.record.thread_id,
        ) == (second.workspace_id, second_thread_id)

        async def finish(opened, path: str, content: bytes) -> None:
            async with opened.session:
                await opened.session.managed.sandbox.files.write(path, content)
                await opened.session.finish()

        await asyncio.gather(
            finish(first_opened, "/workspace/source.txt", b"first result\n"),
            finish(second_opened, "/workspace/source.txt", b"second result\n"),
        )

        assert first_source.read_bytes() == b"first result\n"
        assert second_source.read_bytes() == b"second result\n"
        assert stack.readiness(first)["ready"] is True
        assert stack.readiness(second)["ready"] is True


@pytest.mark.asyncio
async def test_same_thread_race_leaves_one_authoritative_lease_and_reports_the_occupier(
    tmp_path: Path,
) -> None:
    with running_workspace_runtime_stack(tmp_path) as stack:
        workspace = stack.create_workspace(name="Race workspace")
        _write_stable_bytes(workspace.workspace_root / "source.txt", b"baseline\n")
        thread_id = stack.create_bound_thread(workspace)

        first, second = await _open_racing_sessions(
            stack, workspace, thread_id, thread_id
        )
        sessions = [
            item for item in (first, second) if not isinstance(item, BaseException)
        ]
        failures = [item for item in (first, second) if isinstance(item, BaseException)]

        assert len(sessions) == 1
        assert len(failures) == 1
        assert isinstance(failures[0], WorkspaceExecutionSessionError)
        assert failures[0].category == "WORKSPACE_BUSY"
        assert stack.readiness(workspace)["ready"] is True
        readiness = stack.readiness(workspace, thread_id)
        assert readiness["ready"] is False
        assert readiness["reason"] == "WORKSPACE_BUSY"
        assert readiness["occupiedThreadId"] == str(sessions[0].lease.thread_id)
        assert readiness["changeSetId"] is None
        _assert_safe_control_payload(stack, readiness)

        async with sessions[0]:
            await sessions[0].finish()
        assert stack.readiness(workspace, thread_id)["ready"] is True


@pytest.mark.asyncio
async def test_remote_result_conflict_is_exportable_and_abandon_restores_readiness(
    tmp_path: Path,
) -> None:
    with running_workspace_runtime_stack(tmp_path) as stack:
        workspace = stack.create_workspace(name="Conflict workspace")
        source = workspace.workspace_root / "source.txt"
        _write_stable_bytes(source, b"baseline\n")
        thread_id = stack.create_bound_thread(workspace)
        opened = await stack.open_session_resources(
            workspace=workspace, thread_id=thread_id
        )
        remote_result = b"remote result\n"
        local_mutation = b"local mutation\n"

        with pytest.raises(WorkspaceExecutionSessionError) as raised:
            async with opened.session:
                await opened.session.managed.sandbox.files.write(
                    "/workspace/source.txt", remote_result
                )
                _write_stable_bytes(source, local_mutation)
                await opened.session.finish()

        assert raised.value.category == "WORKSPACE_SYNC_CONFLICT"
        assert source.read_bytes() == local_mutation
        assert opened.session.managed.sandbox.kill_calls == 1
        assert stack.readiness(workspace)["ready"] is True
        readiness = stack.readiness(workspace, thread_id)
        assert readiness["ready"] is False
        assert readiness["reason"] == "WORKSPACE_SYNC_CONFLICT"
        change_set_id = str(readiness["changeSetId"])
        _assert_safe_control_payload(
            stack,
            readiness,
            opened.session.managed.record.sandbox_id.get_secret_value(),
        )

        exported = httpx.get(
            f"{stack.agent.url}/workspace-runtime/workspaces/{workspace.workspace_id}/changesets/{change_set_id}/export",
            headers={"Authorization": f"Bearer {stack.agent.ui_token}"},
            timeout=5,
        )
        assert exported.status_code == 200, exported.text
        assert exported.headers["content-type"].startswith("application/zip")
        assert 'filename="' in exported.headers["content-disposition"]
        with ZipFile(BytesIO(exported.content)) as archive:
            assert archive.namelist() == ["changeset.json", "workspace/source.txt"]
            assert archive.read("workspace/source.txt") == remote_result
            manifest = json.loads(archive.read("changeset.json"))
        assert manifest["changesetId"] == change_set_id
        assert manifest["operations"][0]["relativePath"] == "source.txt"

        abandoned = httpx.post(
            f"{stack.agent.url}/workspace-runtime/workspaces/{workspace.workspace_id}/changesets/{change_set_id}/abandon",
            headers={"Authorization": f"Bearer {stack.agent.ui_token}"},
            timeout=5,
        )
        assert abandoned.status_code == 204, abandoned.text
        assert source.read_bytes() == local_mutation
        assert stack.readiness(workspace, thread_id)["ready"] is True


@pytest.mark.asyncio
async def test_cancellation_after_remote_mutation_aborts_and_kills_without_local_write(
    tmp_path: Path,
) -> None:
    with running_workspace_runtime_stack(tmp_path) as stack:
        workspace = stack.create_workspace(name="Cancellation workspace")
        source = workspace.workspace_root / "source.txt"
        _write_stable_bytes(source, b"baseline\n")
        opened = await stack.open_session_resources(
            workspace=workspace,
            thread_id=stack.create_bound_thread(workspace),
        )

        with pytest.raises(asyncio.CancelledError):
            async with opened.session:
                await opened.session.managed.sandbox.files.write(
                    "/workspace/source.txt", b"must not apply\n"
                )
                raise asyncio.CancelledError()

        assert source.read_bytes() == b"baseline\n"
        assert opened.session.managed.sandbox.kill_calls == 1
        assert opened.session.managed.sandbox.running is False
        assert stack.readiness(workspace)["ready"] is True


@pytest.mark.asyncio
async def test_partial_seed_or_result_transfer_fails_closed_without_an_applicable_changeset(
    tmp_path: Path,
) -> None:
    with running_workspace_runtime_stack(tmp_path) as stack:
        seed_workspace = stack.create_workspace(name="Partial seed workspace")
        seed_source = seed_workspace.workspace_root / "seed.txt"
        _write_stable_bytes(seed_source, b"seed baseline\n")
        with pytest.raises(WorkspaceExecutionSessionError) as seed_error:
            await stack.open_session_resources(
                workspace=seed_workspace,
                thread_id=stack.create_bound_thread(seed_workspace),
                fake_e2b=FakeE2BFactory(
                    owner_token=stack.owner_token,
                    fail_write_paths=frozenset({"/workspace/seed.txt"}),
                ),
            )
        assert seed_error.value.category == "WORKSPACE_RUNTIME_UNAVAILABLE"
        assert seed_source.read_bytes() == b"seed baseline\n"
        assert stack.readiness(seed_workspace)["ready"] is True

        result_workspace = stack.create_workspace(name="Partial result workspace")
        result_source = result_workspace.workspace_root / "source.txt"
        _write_stable_bytes(result_source, b"result baseline\n")
        opened = await stack.open_session_resources(
            workspace=result_workspace,
            thread_id=stack.create_bound_thread(result_workspace),
            fake_e2b=FakeE2BFactory(
                owner_token=stack.owner_token,
                truncate_read_paths=frozenset({"/workspace/result.bin"}),
            ),
        )
        with pytest.raises(WorkspaceExecutionSessionError) as result_error:
            async with opened.session:
                await opened.session.managed.sandbox.files.write(
                    "/workspace/result.bin", b"\x00\xff\x10\x80"
                )
                await opened.session.finish()
        assert result_error.value.category == "WORKSPACE_RUNTIME_UNAVAILABLE"
        assert result_source.read_bytes() == b"result baseline\n"
        assert not (result_workspace.workspace_root / "result.bin").exists()
        assert stack.readiness(result_workspace)["ready"] is True


@pytest.mark.asyncio
async def test_provider_outage_aborts_the_ephemeral_lease_without_a_local_write(
    tmp_path: Path,
) -> None:
    with running_workspace_runtime_stack(tmp_path) as stack:
        workspace = stack.create_workspace(name="Provider outage workspace")
        source = workspace.workspace_root / "source.txt"
        _write_stable_bytes(source, b"baseline\n")
        with pytest.raises(WorkspaceExecutionSessionError) as raised:
            await stack.open_session_resources(
                workspace=workspace,
                thread_id=stack.create_bound_thread(workspace),
                fake_e2b=FakeE2BFactory(
                    owner_token=stack.owner_token,
                    fail_create=True,
                ),
            )

        assert raised.value.category == "E2B_UNAVAILABLE"
        assert source.read_bytes() == b"baseline\n"
        assert stack.readiness(workspace)["ready"] is True


@pytest.mark.asyncio
async def test_relink_invalidates_an_old_session_without_writing_the_new_root(
    tmp_path: Path,
) -> None:
    with running_workspace_runtime_stack(tmp_path) as stack:
        old_root = stack.test_root / "linked-old"
        workspace = stack.create_linked_workspace(
            name="Relink workspace", workspace_root=old_root
        )
        old_source = old_root / "source.txt"
        _write_stable_bytes(old_source, b"old baseline\n")
        opened = await stack.open_session_resources(
            workspace=workspace,
            thread_id=stack.create_bound_thread(workspace),
        )
        await opened.session.managed.sandbox.files.write(
            "/workspace/source.txt", b"stale remote result\n"
        )
        new_root = stack.test_root / "linked-new"
        relinked = stack.relink_workspace(workspace, workspace_root=new_root)
        new_source = new_root / "source.txt"
        _write_stable_bytes(new_source, b"new root guard\n")

        with pytest.raises(WorkspaceExecutionSessionError):
            async with opened.session:
                await opened.session.finish()

        assert old_source.read_bytes() == b"old baseline\n"
        assert new_source.read_bytes() == b"new root guard\n"
        assert opened.session.managed.sandbox.kill_calls == 1
        assert stack.readiness(relinked)["ready"] is True


def test_pure_workspace_chat_sends_without_starting_a_sandbox_or_workspace_lease(
    tmp_path: Path,
) -> None:
    with running_workspace_runtime_stack(tmp_path) as stack:
        workspace = stack.create_workspace(name="No credential workspace")
        source = workspace.workspace_root / "source.txt"
        _write_stable_bytes(source, b"baseline\n")
        thread_id = stack.create_bound_thread(workspace)

        run = httpx.post(
            f"{stack.agent.url}/threads/{thread_id}/runs/wait",
            headers={"Authorization": f"Bearer {stack.agent.ui_token}"},
            json={"assistant_id": "agent", "input": {"messages": []}},
            timeout=10,
        )
        assert run.status_code == 200, run.text
        assert "__error__" not in run.json()
        assert not (stack.test_root / "sandbox-provider").exists()
        assert source.read_bytes() == b"baseline\n"
        assert stack.readiness(workspace, thread_id)["ready"] is True
        unresolved = httpx.get(
            f"{stack.api.url}/api/internal/v1/workspace-run-leases/unresolved",
            params={"workspaceId": str(workspace.workspace_id)},
            headers={"Authorization": f"Bearer {stack.api.agent_token}"},
            timeout=5,
        )
        assert unresolved.status_code == 200, unresolved.text
        assert unresolved.json() == []


def test_workspace_bound_graph_factory_executes_the_real_session_over_http(
    tmp_path: Path,
) -> None:
    import httpx

    with running_workspace_runtime_stack(tmp_path) as stack:
        workspace = stack.create_workspace()
        source = workspace.workspace_root / "source.txt"
        deleted = workspace.workspace_root / "delete.txt"
        _write_stable_bytes(source, b"original source\n")
        _write_stable_bytes(deleted, b"remove this\n")
        thread_id = stack.create_bound_thread(workspace)
        runtime_thread = httpx.get(
            f"{stack.agent.url}/threads/{thread_id}",
            headers={"Authorization": f"Bearer {stack.runtime_token}"},
            timeout=5,
        )
        assert runtime_thread.status_code == 200, runtime_thread.text
        from src.agent.workspace.types import WorkspaceRuntimeThreadMetadata

        assert (
            WorkspaceRuntimeThreadMetadata.model_validate(
                runtime_thread.json()["metadata"]
            ).workspace_id
            == workspace.workspace_id
        )

        run = httpx.post(
            f"{stack.agent.url}/threads/{thread_id}/runs/wait",
            headers={"Authorization": f"Bearer {stack.agent.ui_token}"},
            json={
                "assistant_id": "agent",
                "input": {
                    "messages": [{"type": "human", "content": "modify-add-delete"}]
                },
            },
            timeout=30,
        )

        assert run.status_code == 200, run.text
        assert source.read_bytes() == b"updated by deterministic graph\n", run.text
        assert (
            workspace.workspace_root / "result.bin"
        ).read_bytes() == b"\x00\xff\x10\x80"
        assert not deleted.exists()
        assert stack.readiness(workspace)["ready"] is True
        assert _workspace_revision(stack, workspace) == 2
