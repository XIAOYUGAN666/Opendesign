from __future__ import annotations

import json
import os
import shutil
import signal
import socket
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO
from urllib.error import URLError
from urllib.request import urlopen

import pytest
from langgraph_sdk import get_sync_client


PROJECT_ROOT = Path(__file__).resolve().parents[2]
FIXTURE_ROOT = PROJECT_ROOT / "tests" / "fixtures"
STARTUP_TIMEOUT_SECONDS = 30.0
STOP_TIMEOUT_SECONDS = 5.0
MAX_DIAGNOSTIC_LINES = 80


@dataclass(frozen=True)
class _OwnedProcess:
    pid: int
    parent_pid: int
    name: str
    command_line: str


def _windows_process_rows(wql_filter: str) -> list[_OwnedProcess]:
    script = (
        "$rows = Get-CimInstance Win32_Process -Filter '"
        + wql_filter
        + "' | Select-Object ProcessId, ParentProcessId, Name, CommandLine; "
        + "if ($rows) { $rows | ConvertTo-Json -Compress }"
    )
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", script],
        check=True,
        capture_output=True,
        text=True,
        timeout=STOP_TIMEOUT_SECONDS,
    )
    if not result.stdout.strip():
        return []
    payload = json.loads(result.stdout)
    rows = payload if isinstance(payload, list) else [payload]
    return [
        _OwnedProcess(
            pid=int(row["ProcessId"]),
            parent_pid=int(row["ParentProcessId"]),
            name=str(row["Name"]),
            command_line=str(row.get("CommandLine") or ""),
        )
        for row in rows
    ]


def _capture_windows_process_tree(root_pid: int, port: int) -> tuple[_OwnedProcess, ...]:
    root_rows = _windows_process_rows(f"ProcessId = {root_pid}")
    if len(root_rows) != 1:
        raise RuntimeError("Test-owned uv process disappeared before tree capture.")

    expected_port = f"--port {port}"
    captured: dict[int, _OwnedProcess] = {root_pid: root_rows[0]}
    pending = [root_pid]
    while pending:
        parent_pid = pending.pop()
        for child in _windows_process_rows(f"ParentProcessId = {parent_pid}"):
            if child.pid in captured:
                continue
            command = child.command_line.lower()
            if expected_port not in command or "langgraph" not in command:
                raise RuntimeError(
                    "Unexpected descendant in the test-owned Agent Server process tree."
                )
            captured[child.pid] = child
            pending.append(child.pid)

    return tuple(captured.values())


def _matching_windows_processes(
    expected: tuple[_OwnedProcess, ...],
) -> list[_OwnedProcess]:
    if not expected:
        return []
    process_filter = " OR ".join(f"ProcessId = {row.pid}" for row in expected)
    current = {row.pid: row for row in _windows_process_rows(process_filter)}
    return [row for row in expected if current.get(row.pid) == row]


def _extend_windows_process_tree(
    expected: tuple[_OwnedProcess, ...], port: int
) -> tuple[_OwnedProcess, ...]:
    captured = {row.pid: row for row in expected}
    expected_port = f"--port {port}"
    while captured:
        parent_filter = " OR ".join(
            f"ParentProcessId = {process_id}" for process_id in captured
        )
        new_children = []
        for child in _windows_process_rows(parent_filter):
            if child.pid in captured:
                continue
            command = child.command_line.lower()
            if expected_port not in command or "langgraph" not in command:
                raise RuntimeError(
                    "Unexpected descendant in the test-owned Agent Server process tree."
                )
            captured[child.pid] = child
            new_children.append(child)
        if not new_children:
            break
    return tuple(captured.values())


def _port_accepts_connections(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as connection:
        connection.settimeout(0.1)
        return connection.connect_ex(("127.0.0.1", port)) == 0


def _reserve_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def _bounded_output(path: Path) -> str:
    if not path.exists():
        return "<no child output>"
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(lines[-MAX_DIAGNOSTIC_LINES:])


def _wait_for_windows_process_tree(
    expected: tuple[_OwnedProcess, ...], port: int, timeout: float
) -> tuple[tuple[_OwnedProcess, ...], list[_OwnedProcess]]:
    deadline = time.monotonic() + timeout
    tracked = expected
    while time.monotonic() < deadline:
        tracked = _extend_windows_process_tree(tracked, port)
        alive = _matching_windows_processes(tracked)
        if not alive and not _port_accepts_connections(port):
            return tracked, []
        time.sleep(0.05)
    return tracked, _matching_windows_processes(tracked)


def _force_owned_windows_processes(
    alive: list[_OwnedProcess], port: int
) -> None:
    expected_port = f"--port {port}"
    alive_by_pid = {row.pid: row for row in alive}
    roots = [row for row in alive if row.parent_pid not in alive_by_pid]
    for root in roots:
        current = _matching_windows_processes((root,))
        if current != [root]:
            continue
        command = root.command_line.lower()
        if expected_port not in command or "langgraph" not in command:
            raise RuntimeError("Refusing to force an unowned process.")
        subprocess.run(
            ["taskkill", "/PID", str(root.pid), "/T", "/F"],
            check=False,
            capture_output=True,
            timeout=STOP_TIMEOUT_SECONDS,
        )


def _stop_process_tree(
    process: subprocess.Popen[bytes],
    *,
    port: int,
    owned_processes: tuple[_OwnedProcess, ...],
) -> None:
    if os.name == "nt":
        tracked = _extend_windows_process_tree(owned_processes, port)
        if process.poll() is None:
            process.send_signal(signal.CTRL_BREAK_EVENT)

        tracked, alive = _wait_for_windows_process_tree(
            tracked, port, STOP_TIMEOUT_SECONDS
        )
        if alive or _port_accepts_connections(port):
            _force_owned_windows_processes(alive, port)
            tracked, alive = _wait_for_windows_process_tree(
                tracked, port, STOP_TIMEOUT_SECONDS
            )
        if alive or _port_accepts_connections(port):
            raise TimeoutError("Test-owned Agent Server process tree did not stop.")
        process.wait(timeout=0.1)
        return

    if process.poll() is not None:
        return
    os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=STOP_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=STOP_TIMEOUT_SECONDS)


@dataclass
class _TestServer:
    process: subprocess.Popen[bytes]
    port: int
    url: str
    output_path: Path
    output_stream: BinaryIO
    owned_processes: tuple[_OwnedProcess, ...] = field(default_factory=tuple)

    def stop(self) -> None:
        _stop_process_tree(
            self.process,
            port=self.port,
            owned_processes=self.owned_processes,
        )
        close = getattr(self.output_stream, "close", None)
        if close is not None:
            close()


def _write_test_application(directory: Path) -> None:
    shutil.copy2(
        FIXTURE_ROOT / "deterministic_chat_agent.py",
        directory / "deterministic_chat_agent.py",
    )
    (directory / "langgraph.json").write_text(
        json.dumps(
            {
                "dependencies": ["."],
                "graphs": {
                    "agent": "./deterministic_chat_agent.py:agent",
                },
                "env": {},
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def _wait_until_ready(server: _TestServer) -> None:
    deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        if os.name == "nt":
            server.owned_processes = _extend_windows_process_tree(
                server.owned_processes, server.port
            )
        if server.process.poll() is not None:
            _stop_process_tree(
                server.process,
                port=server.port,
                owned_processes=server.owned_processes,
            )
            server.output_stream.close()
            raise RuntimeError(
                "Test Agent Server exited before readiness.\n"
                + _bounded_output(server.output_path)
            )
        try:
            with urlopen(f"{server.url}/ok", timeout=0.25) as response:
                if response.status == 200:
                    return
        except (OSError, URLError):
            time.sleep(0.05)

    _stop_process_tree(
        server.process,
        port=server.port,
        owned_processes=server.owned_processes,
    )
    server.output_stream.close()
    raise TimeoutError(
        "Test Agent Server did not become ready before the deadline.\n"
        + _bounded_output(server.output_path)
    )


def start_test_server(directory: Path) -> _TestServer:
    _write_test_application(directory)
    port = _reserve_loopback_port()
    output_path = directory / f"agent-server-{port}.log"
    output_stream = output_path.open("wb")
    creation_flags = (
        subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    )
    process = subprocess.Popen(
        [
            shutil.which("uv") or "uv",
            "run",
            "--project",
            str(PROJECT_ROOT),
            "langgraph",
            "dev",
            "--config",
            "langgraph.json",
            "--no-browser",
            "--no-reload",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=directory,
        env={**os.environ, "LANGSMITH_TRACING": "false"},
        stdin=subprocess.DEVNULL,
        stdout=output_stream,
        stderr=subprocess.STDOUT,
        creationflags=creation_flags,
        start_new_session=os.name != "nt",
    )
    server = _TestServer(
        process=process,
        port=port,
        url=f"http://127.0.0.1:{port}",
        output_path=output_path,
        output_stream=output_stream,
    )
    if os.name == "nt":
        server.owned_processes = _capture_windows_process_tree(process.pid, port)
    _wait_until_ready(server)
    return server


@pytest.mark.skipif(os.name != "nt", reason="covers the Windows uv launcher tree")
def test_stop_waits_for_the_owned_windows_process_tree_and_closes_port(
    tmp_path: Path,
) -> None:
    server: _TestServer | None = start_test_server(tmp_path)
    owned_processes = server.owned_processes
    port = server.port
    try:
        names = {row.name.lower() for row in owned_processes}
        assert "uv.exe" in names
        assert "langgraph.exe" in names
        assert "python.exe" in names

        server.stop()

        assert _matching_windows_processes(owned_processes) == []
        assert not _port_accepts_connections(port)
        server = None
    finally:
        if server is not None:
            server.stop()


def test_thread_messages_and_todos_survive_agent_server_process_restart(tmp_path: Path) -> None:
    first: _TestServer | None = None
    second: _TestServer | None = None
    try:
        first = start_test_server(tmp_path)
        client = get_sync_client(url=first.url)
        created = client.threads.create(metadata={"title": "持久化测试"})
        thread_id = created["thread_id"]

        client.runs.wait(
            thread_id,
            "agent",
            input={"messages": [{"role": "user", "content": "保留这条消息，验证任务列表"}]},
        )
        first.stop()
        first = None

        persistence_directory = tmp_path / ".langgraph_api"
        assert persistence_directory.is_dir()

        second = start_test_server(tmp_path)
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
    finally:
        if second is not None:
            second.stop()
        if first is not None:
            first.stop()
