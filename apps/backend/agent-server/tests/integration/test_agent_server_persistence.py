from __future__ import annotations

import os
import shutil
import socket
import subprocess
import time
from pathlib import Path

import pytest
from langgraph_sdk import get_sync_client

from tests.support.agent_server_process import (
    running_agent_server,
    stage_fixture_application,
)

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
FIXTURE_ROOT = WORKSPACE_ROOT / "tests" / "fixtures"


def _port_accepts_connections(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as connection:
        connection.settimeout(0.1)
        return connection.connect_ex(("127.0.0.1", port)) == 0


def _matching_windows_processes(pids: tuple[int, ...]) -> list[int]:
    if not pids:
        return []
    process_filter = " OR ".join(f"ProcessId = {pid}" for pid in pids)
    script = (
        "$rows = Get-CimInstance Win32_Process -Filter '"
        + process_filter
        + "' | Select-Object -ExpandProperty ProcessId; "
        + "if ($rows) { $rows | ConvertTo-Json -Compress }"
    )
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", script],
        check=True,
        capture_output=True,
        text=True,
    )
    return [int(value) for value in result.stdout.split() if value.isdigit()]


@pytest.mark.skipif(os.name != "nt", reason="covers the Windows Agent Server tree")
def test_stop_waits_for_the_owned_windows_process_tree_and_closes_port(
    tmp_path: Path,
) -> None:
    stage_fixture_application(
        tmp_path,
        fixture_root=FIXTURE_ROOT,
        fixture_names=("deterministic_chat_agent.py",),
        config_name="langgraph.json",
    )
    with running_agent_server(tmp_path, workspace_root=WORKSPACE_ROOT) as server:
        owned_pids = tuple(row.pid for row in server.owned_processes)
        names = {row.name.lower() for row in server.owned_processes}
        assert "langgraph.exe" in names
        assert "python.exe" in names

        server.stop()

        assert _matching_windows_processes(owned_pids) == []
        assert not _port_accepts_connections(server.port)


def test_thread_messages_and_todos_survive_agent_server_process_restart(
    tmp_path: Path,
) -> None:
    stage_fixture_application(
        tmp_path,
        fixture_root=FIXTURE_ROOT,
        fixture_names=("deterministic_chat_agent.py",),
        config_name="langgraph.json",
    )
    with running_agent_server(tmp_path, workspace_root=WORKSPACE_ROOT) as first:
        client = get_sync_client(url=first.url)
        created = client.threads.create(metadata={"title": "持久化测试"})
        thread_id = created["thread_id"]

        client.runs.wait(
            thread_id,
            "agent",
            input={
                "messages": [
                    {"role": "user", "content": "保留这条消息，验证任务列表"}
                ]
            },
        )

    persistence_directory = tmp_path / ".langgraph_api"
    assert persistence_directory.is_dir()

    with running_agent_server(tmp_path, workspace_root=WORKSPACE_ROOT) as second:
        restored = get_sync_client(url=second.url)
        rows = restored.threads.search(ids=[thread_id])
        state = restored.threads.get_state(thread_id)

        assert [row["thread_id"] for row in rows] == [thread_id]
        assert state["values"]["messages"][-2]["content"] == "保留这条消息，验证任务列表"
        assert (
            "deterministic streamed answer"
            in state["values"]["messages"][-1]["content"]
        )
        assert state["values"]["todos"] == [
            {"content": "读取模型", "status": "completed"},
            {"content": "检查荷载组合", "status": "completed"},
            {"content": "复核结果", "status": "completed"},
        ]


def test_state_history_reads_preserve_periodic_checkpoint_flush(tmp_path: Path) -> None:
    """Read a quiescent disk snapshot without relying on graceful-close flushing."""
    application = tmp_path / "writer"
    restored_application = tmp_path / "snapshot-reader"
    for directory in (application, restored_application):
        stage_fixture_application(
            directory,
            fixture_root=FIXTURE_ROOT,
            fixture_names=("deterministic_chat_agent.py",),
            config_name="langgraph.json",
        )

    with running_agent_server(application, workspace_root=WORKSPACE_ROOT) as first:
        client = get_sync_client(url=first.url)
        thread_id = client.threads.create()["thread_id"]
        # First tick must retain empty-but-live checkpoint shards.
        time.sleep(11)
        client.runs.wait(
            thread_id,
            "agent",
            input={"messages": [{"role": "user", "content": "periodic flush proof"}]},
        )
        expected = client.threads.get_state(thread_id)
        expected_checkpoint = expected["checkpoint"]["checkpoint_id"]
        assert client.threads.get_history(thread_id, limit=3)

        checkpoint_file = application / ".langgraph_api" / ".langgraph_checkpoint.1.pckl"
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            if (
                checkpoint_file.exists()
                and thread_id.encode() in checkpoint_file.read_bytes()
            ):
                break
            time.sleep(0.1)
        else:
            raise AssertionError(
                "state/history reads disabled mid-session checkpoint flush"
            )

        # No real state directory or running engineering process is involved.
        shutil.copytree(
            application / ".langgraph_api",
            restored_application / ".langgraph_api",
        )

    with running_agent_server(
        restored_application, workspace_root=WORKSPACE_ROOT
    ) as second:
        reader = get_sync_client(url=second.url)
        restored = reader.threads.get_state(thread_id)
        assert restored["checkpoint"]["checkpoint_id"] == expected_checkpoint
        assert restored["values"] == expected["values"]
        assert restored["next"] == []
        assert restored["tasks"] == []
        history = reader.threads.get_history(thread_id, limit=3)
        assert history[0]["checkpoint"]["checkpoint_id"] == expected_checkpoint
