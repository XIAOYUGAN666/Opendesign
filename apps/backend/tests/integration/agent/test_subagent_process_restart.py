"""Restart the actual Agent Server process and read only standard HTTP contracts."""

import json
import shutil
import time
from datetime import datetime
from pathlib import Path

import httpx
import pytest

from tests.support.agent_server_process import running_agent_server


def eventually(callback):
    deadline = time.monotonic() + 35
    while True:
        value = callback()
        if value:
            return value
        if time.monotonic() > deadline:
            raise AssertionError("restart fixture did not reach the expected state")
        time.sleep(0.1)


@pytest.mark.parametrize("scenario", ["complete", "error", "cancelled"])
def test_child_transcript_and_run_facts_survive_real_server_restart(tmp_path, scenario):
    terminal = scenario
    workspace = Path(__file__).resolve().parents[3]
    fixture = workspace / "tests/fixtures/subagent_restart_agent.py"
    (tmp_path / "langgraph.json").write_text(
        json.dumps(
            {
                "dependencies": [str(workspace)],
                "graphs": {"agent": f"{fixture.as_posix()}:agent"},
                "env": {},
            }
        ),
        encoding="utf-8",
    )
    with running_agent_server(tmp_path, workspace_root=workspace) as server:
        with httpx.Client(base_url=server.url, timeout=45) as client:
            thread = (
                client.post("/threads", json={}).raise_for_status().json()["thread_id"]
            )
            run = (
                client.post(
                    f"/threads/{thread}/runs",
                    json={
                        "assistant_id": "agent",
                        "input": {
                            "messages": [{"type": "human", "content": "restart test"}]
                        },
                        "config": {"configurable": {"restart_case": scenario}},
                    },
                )
                .raise_for_status()
                .json()["run_id"]
            )
            params = {
                "namespace": f"task-sessions.{thread}",
                "key": f"summary:{run}:restart-task",
            }
            transcript_params = {**params, "key": f"transcript:{run}:restart-task"}
            if terminal == "cancelled":
                eventually(
                    lambda: (
                        "lookup-restart"
                        in client.get("/store/items", params=transcript_params).text
                    )
                )
                client.post(
                    f"/threads/{thread}/runs/{run}/cancel", params={"wait": "true"}
                ).raise_for_status()

            def terminal_summary():
                response = (
                    client.get("/store/items", params=params).raise_for_status().json()
                )
                value = response.get("value", {}) if response else {}
                return value if value.get("terminal") == terminal else None

            summary = eventually(terminal_summary)
            before = (
                client.get("/store/items", params=transcript_params)
                .raise_for_status()
                .json()["value"]
            )
            assert "RESTART_CHILD_PROMPT" in str(before["messages"])
            assert "RESTART_COMMENTARY" in str(before["messages"])
            assert "lookup-restart" in str(before["messages"])
            if terminal == "complete":
                assert "RESTART_TOOL_RESULT" in str(before["messages"])
                assert "RESTART_CHILD_ANSWER" in str(before["messages"])
                # The 1.2s fixture delay is measured by independent wall-clock
                # observations. Allow 50ms scheduling/clock granularity while
                # still requiring the long tool and final answer above.
                assert (
                    datetime.fromisoformat(summary["terminalAt"])
                    - datetime.fromisoformat(summary["startedAt"])
                ).total_seconds() >= 1.15
            # Wait for this disposable dev Store's own flush before forcing the
            # process tree down. This proves restart recovery, not power-loss fsync.
            store_file = tmp_path / ".langgraph_api/store.pckl"
            eventually(
                lambda: (
                    store_file.exists()
                    and summary["terminalAt"].encode() in store_file.read_bytes()
                )
            )
        first_pid = server.process.pid
    relocated = tmp_path / "relocated"
    relocated.mkdir()
    shutil.copy2(tmp_path / "langgraph.json", relocated / "langgraph.json")
    shutil.copytree(tmp_path / ".langgraph_api", relocated / ".langgraph_api")
    with running_agent_server(relocated, workspace_root=workspace) as server:
        assert server.process.pid != first_pid
        with httpx.Client(base_url=server.url, timeout=45) as client:
            assert (
                client.get("/store/items", params=params)
                .raise_for_status()
                .json()["value"]
                == summary
            )
            assert (
                client.get("/store/items", params=transcript_params)
                .raise_for_status()
                .json()["value"]
                == before
            )
            listed = (
                client.post(
                    "/store/items/search",
                    json={
                        "namespace_prefix": ["task-sessions", thread],
                        "filter": {"kind": "summary"},
                        "limit": 100,
                    },
                )
                .raise_for_status()
                .json()["items"]
            )
            assert [item["value"] for item in listed] == [summary]
