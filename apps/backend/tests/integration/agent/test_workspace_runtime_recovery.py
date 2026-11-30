from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

import httpx
import pytest
from langgraph.store.memory import InMemoryStore

from src.agent.workspace.session import WorkspaceExecutionSession
from src.agent.workspace.filesystem.sync import WorkspaceSynchronizer
from tests.support.workspace_runtime_stack import (
    FakeE2BFactory,
    running_workspace_runtime_stack,
)


def _write_stable_bytes(path: Path, content: bytes) -> None:
    with path.open("wb") as output:
        output.write(content)
        output.flush()
        os.fsync(output.fileno())


async def _race_for_one_session(stack, workspace, first_thread_id, second_thread_id):
    barrier = asyncio.Barrier(2)

    async def open_after_barrier(thread_id):
        await barrier.wait()
        return await stack.open_session_resources(
            workspace=workspace,
            thread_id=thread_id,
            fake_e2b=FakeE2BFactory(owner_token=stack.owner_token),
            store=InMemoryStore(),
        )

    candidates = await asyncio.gather(
        open_after_barrier(first_thread_id),
        open_after_barrier(second_thread_id),
        return_exceptions=True,
    )
    sessions = [
        candidate
        for candidate in candidates
        if not isinstance(candidate, BaseException)
    ]
    failures = [
        candidate for candidate in candidates if isinstance(candidate, BaseException)
    ]
    assert len(sessions) == 1
    assert len(failures) == 1
    assert getattr(failures[0], "category", None) == "WORKSPACE_BUSY"
    return sessions[0]


def test_readiness_hides_interrupted_sandbox_and_session_routes_are_retired(
    tmp_path: Path,
) -> None:
    with running_workspace_runtime_stack(tmp_path) as stack:
        workspace = stack.create_workspace(name="Reconnect workspace")
        source = workspace.workspace_root / "source.txt"
        _write_stable_bytes(source, b"baseline\n")
        thread_id = stack.create_bound_thread(workspace)
        remote_result = b"recovered result\n"

        interrupted = httpx.post(
            f"{stack.agent.url}/threads/{thread_id}/runs/wait",
            headers={"Authorization": f"Bearer {stack.agent.ui_token}"},
            json={
                "assistant_id": "agent",
                "input": {
                    "messages": [{"type": "human", "content": "interrupt-after-modify"}]
                },
            },
            timeout=30,
        )
        assert interrupted.status_code == 200, interrupted.text
        assert "__interrupt__" in interrupted.json()
        assert source.read_bytes() == b"baseline\n"
        before = stack.readiness(workspace, thread_id)
        assert before["ready"] is True
        assert before["reason"] is None

        reconciled = httpx.post(
            f"{stack.agent.url}/workspace-runtime/reconcile",
            headers={"Authorization": f"Bearer {stack.runtime_token}"},
            json={"schemaVersion": 1},
            timeout=5,
        )
        assert reconciled.status_code == 204, reconciled.text
        assert source.read_bytes() == b"baseline\n"
        assert stack.readiness(workspace, thread_id)["ready"] is True

        retired_route = httpx.post(
            f"{stack.agent.url}/workspace-runtime/workspaces/{workspace.workspace_id}/session/recover",
            params={"bindingVersion": workspace.workspace_binding_version},
            headers={"Authorization": f"Bearer {stack.agent.ui_token}"},
            timeout=5,
        )
        assert retired_route.status_code == 404, retired_route.text
        assert source.read_bytes() == b"baseline\n"
        assert remote_result not in source.read_bytes()


def test_injected_api_journal_crash_requires_explicit_recovery_without_a_mixed_result(
    tmp_path: Path,
) -> None:
    with running_workspace_runtime_stack(tmp_path, inject_apply_crash=True) as stack:
        workspace = stack.create_workspace(name="Journal recovery workspace")
        source = workspace.workspace_root / "source.txt"
        deleted = workspace.workspace_root / "delete.txt"
        _write_stable_bytes(source, b"original source\n")
        _write_stable_bytes(deleted, b"remove this\n")
        thread_id = stack.create_bound_thread(workspace)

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
        payload = run.json()
        assert payload["__error__"]["message"] == "WORKSPACE_APPLY_RECOVERY_REQUIRED"
        visible_output = json.dumps(payload, ensure_ascii=False)
        assert str(stack.test_root) not in visible_output
        assert stack.api.agent_token not in visible_output
        assert stack.runtime_token not in visible_output

        readiness = stack.readiness(workspace, thread_id)
        assert readiness["reason"] == "WORKSPACE_APPLY_RECOVERY_REQUIRED"
        change_set_id = str(readiness["changeSetId"])
        assert not (
            source.read_bytes() == b"updated by deterministic graph\n"
            and (workspace.workspace_root / "result.bin").exists()
            and not deleted.exists()
        )

        recovered = httpx.post(
            f"{stack.agent.url}/workspace-runtime/workspaces/{workspace.workspace_id}/changesets/{change_set_id}/recover",
            headers={"Authorization": f"Bearer {stack.agent.ui_token}"},
            timeout=5,
        )
        assert recovered.status_code == 204, recovered.text
        assert source.read_bytes() == b"original source\n"
        assert deleted.read_bytes() == b"remove this\n"
        assert not (workspace.workspace_root / "result.bin").exists()
        assert stack.readiness(workspace, thread_id)["ready"] is True


@pytest.mark.asyncio
async def test_same_thread_race_and_reconnect_reseed_over_twenty_runs(
    tmp_path: Path,
) -> None:
    with running_workspace_runtime_stack(tmp_path) as stack:
        workspace = stack.create_workspace(name="Repeated recovery workspace")
        source = workspace.workspace_root / "source.txt"
        _write_stable_bytes(source, b"initial\n")
        thread_id = stack.create_bound_thread(workspace)

        for iteration in range(20):
            winner = await _race_for_one_session(
                stack, workspace, thread_id, thread_id
            )
            async with winner.session:
                await winner.session.finish()
            assert stack.readiness(workspace, thread_id)["ready"] is True

            opened = await stack.open_session_resources(
                workspace=workspace,
                thread_id=thread_id,
            )
            baseline = source.read_bytes()
            expected = f"recovered {iteration}\n".encode("utf-8")
            async with opened.session:
                await opened.session.managed.sandbox.files.write(
                    "/workspace/source.txt", b"unsealed interrupted content\n"
                )

            assert source.read_bytes() == baseline
            record = await opened.repository.get(workspace.workspace_id, thread_id)
            assert record is not None
            assert record.state == "idle"
            reconnected = await WorkspaceExecutionSession.reconnect(
                api=opened.api,
                lifecycle=opened.lifecycle,
                synchronizer=WorkspaceSynchronizer(opened.api),
                lease=opened.session.lease,
                snapshot=opened.session.snapshot,
                record=record,
                workspace_binding_version=workspace.workspace_binding_version,
                expected_network_mode="offline",
                expected_profile_revision=record.permission_profile_revision,
            )
            async with reconnected:
                files = reconnected.managed.sandbox.files
                assert await files.read("/workspace/source.txt", format="bytes") == baseline
                await files.write("/workspace/source.txt", expected)
                await reconnected.finish()

            assert source.read_bytes() == expected
            assert stack.readiness(workspace, thread_id)["ready"] is True
