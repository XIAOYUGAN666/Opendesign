from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

import httpx
import pytest
from langgraph.store.memory import InMemoryStore

from app.project_runtime.session import ProjectExecutionSession
from app.project_runtime.workspace.sync import WorkspaceSynchronizer
from tests.support.project_runtime_stack import (
    FakeE2BFactory,
    running_project_runtime_stack,
)


def _write_stable_bytes(path: Path, content: bytes) -> None:
    with path.open("wb") as output:
        output.write(content)
        output.flush()
        os.fsync(output.fileno())


async def _race_for_one_session(stack, project, first_thread_id, second_thread_id):
    barrier = asyncio.Barrier(2)

    async def open_after_barrier(thread_id):
        await barrier.wait()
        return await stack.open_session_resources(
            project=project,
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
    assert getattr(failures[0], "category", None) == "PROJECT_WORKSPACE_BUSY"
    return sessions[0]


@pytest.mark.asyncio
async def test_reconcile_is_non_executing_and_an_exact_interrupted_mapping_can_reconnect_once(
    tmp_path: Path,
) -> None:
    with running_project_runtime_stack(tmp_path) as stack:
        project = stack.create_project(name="Reconnect project")
        source = project.workspace_root / "source.txt"
        _write_stable_bytes(source, b"baseline\n")
        thread_id = stack.create_bound_thread(project)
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
        before = stack.readiness(project)
        assert before["reason"] == "SANDBOX_RECOVERY_REQUIRED"

        reconciled = httpx.post(
            f"{stack.agent.url}/project-runtime/reconcile",
            headers={"Authorization": f"Bearer {stack.runtime_token}"},
            json={"schemaVersion": 1},
            timeout=5,
        )
        assert reconciled.status_code == 204, reconciled.text
        assert source.read_bytes() == b"baseline\n"
        assert stack.readiness(project)["reason"] == "SANDBOX_RECOVERY_REQUIRED"

        recovered = httpx.post(
            f"{stack.agent.url}/project-runtime/projects/{project.project_id}/session/recover",
            params={"bindingVersion": project.workspace_binding_version},
            headers={"Authorization": f"Bearer {stack.agent.ui_token}"},
            timeout=30,
        )
        assert recovered.status_code == 204, recovered.text

        assert source.read_bytes() == remote_result
        assert stack.readiness(project)["ready"] is True


def test_injected_api_journal_crash_requires_explicit_recovery_without_a_mixed_result(
    tmp_path: Path,
) -> None:
    with running_project_runtime_stack(tmp_path, inject_apply_crash=True) as stack:
        project = stack.create_project(name="Journal recovery project")
        source = project.workspace_root / "source.txt"
        deleted = project.workspace_root / "delete.txt"
        _write_stable_bytes(source, b"original source\n")
        _write_stable_bytes(deleted, b"remove this\n")
        thread_id = stack.create_bound_thread(project)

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

        readiness = stack.readiness(project)
        assert readiness["reason"] == "WORKSPACE_APPLY_RECOVERY_REQUIRED"
        change_set_id = str(readiness["changeSetId"])
        assert not (
            source.read_bytes() == b"updated by deterministic graph\n"
            and (project.workspace_root / "result.bin").exists()
            and not deleted.exists()
        )

        recovered = httpx.post(
            f"{stack.agent.url}/project-runtime/projects/{project.project_id}/changesets/{change_set_id}/recover",
            headers={"Authorization": f"Bearer {stack.agent.ui_token}"},
            timeout=5,
        )
        assert recovered.status_code == 204, recovered.text
        assert source.read_bytes() == b"original source\n"
        assert deleted.read_bytes() == b"remove this\n"
        assert not (project.workspace_root / "result.bin").exists()
        assert stack.readiness(project)["ready"] is True


@pytest.mark.asyncio
async def test_same_project_race_and_interrupted_recovery_remain_deterministic_over_twenty_runs(
    tmp_path: Path,
) -> None:
    with running_project_runtime_stack(tmp_path) as stack:
        project = stack.create_project(name="Repeated recovery project")
        source = project.workspace_root / "source.txt"
        _write_stable_bytes(source, b"initial\n")
        first_thread_id = stack.create_bound_thread(project)
        second_thread_id = stack.create_bound_thread(project)

        for iteration in range(20):
            winner = await _race_for_one_session(
                stack, project, first_thread_id, second_thread_id
            )
            async with winner.session:
                await winner.session.finish()
            assert stack.readiness(project)["ready"] is True

            opened = await stack.open_session_resources(
                project=project,
                thread_id=first_thread_id,
            )
            expected = f"recovered {iteration}\n".encode("utf-8")
            async with opened.session:
                await opened.session.managed.sandbox.files.write(
                    "/workspace/source.txt", expected
                )

            record = await opened.repository.get(project.project_id)
            assert record is not None
            assert record.state == "interrupted"
            reconnected = await ProjectExecutionSession.reconnect(
                api=opened.api,
                lifecycle=opened.lifecycle,
                synchronizer=WorkspaceSynchronizer(opened.api),
                lease=opened.session.lease,
                snapshot=opened.session.snapshot,
                record=record,
                workspace_binding_version=project.workspace_binding_version,
                expected_network_mode="offline",
                expected_profile_revision=record.permission_profile_revision,
            )
            async with reconnected:
                await reconnected.finish()

            assert source.read_bytes() == expected
            assert stack.readiness(project)["ready"] is True
