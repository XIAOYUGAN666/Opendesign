from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
from langgraph_sdk import get_sync_client

from tests.support.agent_server_process import (
    TestAgentServer,
    running_agent_server,
    wait_for_fixture_checkpoint,
)


WORKSPACE_ROOT = Path(__file__).resolve().parents[2]


def _client(server: TestAgentServer):
    return get_sync_client(
        url=server.url,
        headers={"authorization": f"Bearer {server.internal_token}"},
    )


def _interrupt_id(state: dict[str, object]) -> str:
    tasks = state["tasks"]
    return tasks[0]["interrupts"][0]["id"]


def _ui_resume(
    server: TestAgentServer, thread_id: str, interrupt_id: str
) -> httpx.Response:
    with httpx.Client(base_url=server.url, timeout=10) as client:
        return client.post(
            f"/threads/{thread_id}/runs/wait",
            json={
                "assistant_id": "phase0_grant",
                "command": {
                    "resume": {"interrupt_id": interrupt_id, "option_id": "thread"}
                },
                "durability": "sync",
            },
            headers={"authorization": f"Bearer {server.ui_token}"},
        )


def test_server_generated_grant_survives_pending_and_completed_restart(
    phase0_application: Path,
) -> None:
    with running_agent_server(
        phase0_application,
        workspace_root=WORKSPACE_ROOT,
        config_name="phase0.langgraph.json",
    ) as first:
        client = _client(first)
        thread = client.threads.create(graph_id="phase0_grant")
        thread_id = thread["thread_id"]
        client.runs.wait(
            thread_id, "phase0_grant", input={"probe": "start"}, durability="sync"
        )
        pending = client.threads.get_state(thread_id)
        interrupt_id = _interrupt_id(pending)
        wait_for_fixture_checkpoint(
            first,
            pending["checkpoint"]["checkpoint_id"],
            blob_markers=(b"probe", b"start"),
            write_markers=(interrupt_id.encode(),),
        )

    with running_agent_server(
        phase0_application,
        workspace_root=WORKSPACE_ROOT,
        config_name="phase0.langgraph.json",
    ) as second:
        client = _client(second)
        restored_pending = client.threads.get_state(thread_id)
        assert _interrupt_id(restored_pending) == interrupt_id
        client.runs.wait(
            thread_id,
            "phase0_grant",
            command={
                "resume": {"interrupt_id": interrupt_id, "option_id": "thread"}
            },
            durability="sync",
        )
        completed = client.threads.get_state(thread_id)
        before = completed["values"]
        assert before["completed"] is True
        assert before["grants"] == [
            {
                "source_interrupt_id": interrupt_id,
                "descriptor_hash": "fixed-server-descriptor",
            }
        ]
        wait_for_fixture_checkpoint(
            second,
            completed["checkpoint"]["checkpoint_id"],
            blob_markers=(b"fixed-server-descriptor", b"completed"),
        )

    with running_agent_server(
        phase0_application,
        workspace_root=WORKSPACE_ROOT,
        config_name="phase0.langgraph.json",
    ) as third:
        after = _client(third).threads.get_state(thread_id)["values"]
        assert after["grants"] == before["grants"]
        assert after["completed"] is True


def test_ui_resume_rejects_stale_and_concurrent_duplicate_interrupt_ids(
    phase0_server: TestAgentServer,
) -> None:
    server = phase0_server
    internal = _client(server)
    thread = internal.threads.create(graph_id="phase0_grant")
    thread_id = thread["thread_id"]
    internal.runs.wait(
        thread_id, "phase0_grant", input={"probe": "start"}, durability="sync"
    )
    interrupt_id = _interrupt_id(internal.threads.get_state(thread_id))

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(
            executor.map(
                lambda _: _ui_resume(server, thread_id, interrupt_id), range(2)
            )
        )
    assert sorted(response.status_code for response in responses) == [200, 409]

    stale = _ui_resume(server, thread_id, "not-the-pending-interrupt")
    assert stale.status_code == 409
    state = internal.threads.get_state(thread_id)["values"]
    assert state["grants"] == [
        {
            "source_interrupt_id": interrupt_id,
            "descriptor_hash": "fixed-server-descriptor",
        }
    ]
