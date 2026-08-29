from __future__ import annotations

import json
import os
import shutil
import signal
import socket
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from langgraph_sdk import get_sync_client


PROJECT_ROOT = Path(__file__).resolve().parents[2]
FIXTURE_ROOT = PROJECT_ROOT / "tests" / "fixtures"
STARTUP_TIMEOUT_SECONDS = 30.0
STOP_TIMEOUT_SECONDS = 5.0
MAX_DIAGNOSTIC_LINES = 80


def _reserve_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def _bounded_output(path: Path) -> str:
    if not path.exists():
        return "<no child output>"
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(lines[-MAX_DIAGNOSTIC_LINES:])


def _stop_process_tree(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return

    if os.name == "nt":
        process.send_signal(signal.CTRL_BREAK_EVENT)
    else:
        os.killpg(process.pid, signal.SIGTERM)

    try:
        process.wait(timeout=STOP_TIMEOUT_SECONDS)
        return
    except subprocess.TimeoutExpired:
        pass

    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            check=False,
            capture_output=True,
            timeout=STOP_TIMEOUT_SECONDS,
        )
    else:
        os.killpg(process.pid, signal.SIGKILL)
    process.wait(timeout=STOP_TIMEOUT_SECONDS)


@dataclass
class _TestServer:
    process: subprocess.Popen[bytes]
    url: str
    output_path: Path
    output_stream: object

    def stop(self) -> None:
        _stop_process_tree(self.process)
        close = getattr(self.output_stream, "close", None)
        if close is not None:
            close()


def _write_test_application(directory: Path) -> None:
    shutil.copy2(
        FIXTURE_ROOT / "workbench_deterministic_agent.py",
        directory / "workbench_deterministic_agent.py",
    )
    (directory / "langgraph.json").write_text(
        json.dumps(
            {
                "dependencies": ["."],
                "graphs": {
                    "agent": "./workbench_deterministic_agent.py:agent",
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
        if server.process.poll() is not None:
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

    _stop_process_tree(server.process)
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
        url=f"http://127.0.0.1:{port}",
        output_path=output_path,
        output_stream=output_stream,
    )
    _wait_until_ready(server)
    return server


def test_thread_and_messages_survive_agent_server_process_restart(tmp_path: Path) -> None:
    first: _TestServer | None = None
    second: _TestServer | None = None
    try:
        first = start_test_server(tmp_path)
        client = get_sync_client(url=first.url)
        created = client.threads.create(metadata={"opendesign_title": "持久化测试"})
        thread_id = created["thread_id"]

        client.runs.wait(
            thread_id,
            "agent",
            input={"messages": [{"role": "user", "content": "保留这条消息"}]},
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
        assert state["values"]["messages"][-2]["content"] == "保留这条消息"
        assert (
            "deterministic streamed answer"
            in state["values"]["messages"][-1]["content"]
        )
    finally:
        if second is not None:
            second.stop()
        if first is not None:
            first.stop()
