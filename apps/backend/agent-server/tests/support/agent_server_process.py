from __future__ import annotations

import base64
import contextlib
import json
import os
import secrets
import shutil
import signal
import socket
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO, Iterator, Mapping
from urllib.error import URLError
from urllib.request import Request, urlopen


STARTUP_TIMEOUT_SECONDS = 30.0
STOP_TIMEOUT_SECONDS = 5.0
MAX_DIAGNOSTIC_LINES = 80


@dataclass(frozen=True)
class _OwnedProcess:
    pid: int
    parent_pid: int
    name: str
    command_line: str


def _decode_windows_process_rows(payload_text: str) -> list[_OwnedProcess]:
    if not payload_text.strip():
        return []
    payload = json.loads(payload_text)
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


def _run_windows_process_query(script: str) -> list[_OwnedProcess]:
    encoded_script = (
        "$payload = (& { "
        + script
        + " } | Out-String).Trim(); "
        + "if ($payload) { [Console]::Out.WriteLine("
        + "[Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($payload))) }"
    )
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", encoded_script],
        check=True,
        capture_output=True,
        timeout=STOP_TIMEOUT_SECONDS,
    )
    encoded_payload = result.stdout.strip()
    if not encoded_payload:
        return []
    payload_text = base64.b64decode(encoded_payload, validate=True).decode("utf-8")
    return _decode_windows_process_rows(payload_text)


def _windows_process_rows(wql_filter: str) -> list[_OwnedProcess]:
    return _run_windows_process_query(
        "$rows = Get-CimInstance Win32_Process -Filter '"
        + wql_filter
        + "' | Select-Object ProcessId, ParentProcessId, Name, CommandLine; "
        + "if ($rows) { $rows | ConvertTo-Json -Compress }"
    )


def _all_windows_process_rows() -> list[_OwnedProcess]:
    return _run_windows_process_query(
        "$rows = Get-CimInstance Win32_Process | "
        + "Select-Object ProcessId, ParentProcessId, Name, CommandLine; "
        + "if ($rows) { $rows | ConvertTo-Json -Compress }"
    )


def _children_by_parent(
    rows: list[_OwnedProcess],
) -> dict[int, list[_OwnedProcess]]:
    children: dict[int, list[_OwnedProcess]] = {}
    for row in rows:
        children.setdefault(row.parent_pid, []).append(row)
    return children


def _capture_windows_process_tree(
    root_pid: int, *, allow_exited_root: bool = False
) -> tuple[_OwnedProcess, ...]:
    rows = _all_windows_process_rows()
    rows_by_pid = {row.pid: row for row in rows}
    children = _children_by_parent(rows)
    root = rows_by_pid.get(root_pid)
    if root is None:
        if not allow_exited_root:
            raise RuntimeError("Test-owned root process disappeared before tree capture.")
        root_children = children.get(root_pid, [])
        if not root_children:
            return ()
        captured = {row.pid: row for row in root_children}
        pending = [row.pid for row in root_children]
    else:
        captured = {root_pid: root}
        pending = [root_pid]

    while pending:
        parent_pid = pending.pop()
        for child in children.get(parent_pid, []):
            if child.pid not in captured:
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
    return [
        row
        for row in expected
        if (observed := current.get(row.pid)) is not None
        and observed.name == row.name
        and observed.command_line == row.command_line
    ]


def _extend_windows_process_tree(
    expected: tuple[_OwnedProcess, ...],
) -> tuple[_OwnedProcess, ...]:
    captured = {row.pid: row for row in expected}
    if not captured:
        return ()
    children = _children_by_parent(_all_windows_process_rows())
    pending = list(captured)
    while pending:
        parent_pid = pending.pop()
        for child in children.get(parent_pid, []):
            if child.pid in captured:
                continue
            captured[child.pid] = child
            pending.append(child.pid)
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
    expected: tuple[_OwnedProcess, ...],
    *,
    port: int | None,
    timeout: float,
) -> tuple[tuple[_OwnedProcess, ...], list[_OwnedProcess]]:
    deadline = time.monotonic() + timeout
    tracked = expected
    while time.monotonic() < deadline:
        tracked = _extend_windows_process_tree(tracked)
        alive = _matching_windows_processes(tracked)
        if not alive and (port is None or not _port_accepts_connections(port)):
            return tracked, []
        time.sleep(0.05)
    return tracked, _matching_windows_processes(tracked)


def _force_owned_windows_processes(alive: list[_OwnedProcess]) -> None:
    alive_by_pid = {row.pid: row for row in alive}
    roots = [row for row in alive if row.parent_pid not in alive_by_pid]
    for root in roots:
        if _matching_windows_processes((root,)) != [root]:
            continue
        subprocess.run(
            ["taskkill", "/PID", str(root.pid), "/T", "/F"],
            check=False,
            capture_output=True,
            timeout=STOP_TIMEOUT_SECONDS,
        )


def _stop_process_tree(
    process: subprocess.Popen[bytes],
    *,
    port: int | None,
    owned_processes: tuple[_OwnedProcess, ...],
) -> None:
    if os.name == "nt":
        tracked = _extend_windows_process_tree(owned_processes)
        if process.poll() is None:
            process.send_signal(signal.CTRL_BREAK_EVENT)

        tracked, alive = _wait_for_windows_process_tree(
            tracked, port=port, timeout=STOP_TIMEOUT_SECONDS
        )
        if alive or (port is not None and _port_accepts_connections(port)):
            _force_owned_windows_processes(alive)
            tracked, alive = _wait_for_windows_process_tree(
                tracked, port=port, timeout=STOP_TIMEOUT_SECONDS
            )
        if alive or (port is not None and _port_accepts_connections(port)):
            raise TimeoutError("Test-owned process tree did not stop.")
        with contextlib.suppress(subprocess.TimeoutExpired):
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
class TestAgentServer:
    __test__ = False

    process: subprocess.Popen[bytes]
    port: int
    url: str
    output_path: Path
    internal_token: str
    ui_token: str
    control_token: str
    output_stream: BinaryIO = field(repr=False)
    owned_processes: tuple[_OwnedProcess, ...] = field(default_factory=tuple)
    _stopped: bool = field(default=False, init=False, repr=False)

    def stop(self) -> None:
        if self._stopped:
            return
        try:
            _stop_process_tree(
                self.process,
                port=self.port,
                owned_processes=self.owned_processes,
            )
        finally:
            self.output_stream.close()
            self._stopped = True


def stage_fixture_application(
    destination: Path,
    *,
    fixture_root: Path,
    fixture_names: tuple[str, ...],
    config_name: str,
) -> Path:
    destination.mkdir(parents=True, exist_ok=True)
    for fixture_name in fixture_names:
        source = fixture_root / fixture_name
        if not source.is_file():
            raise FileNotFoundError(f"Fixture does not exist: {source}")
        target = destination / fixture_name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)

    config_target = destination / config_name
    if config_target.exists():
        return destination
    config_fixture = fixture_root / config_name
    if config_fixture.is_file():
        shutil.copy2(config_fixture, config_target)
        return destination
    if not fixture_names:
        raise ValueError("At least one fixture is required to generate a config.")
    module_name = Path(fixture_names[0]).stem
    config_target.write_text(
        json.dumps(
            {
                "dependencies": ["."],
                "graphs": {"agent": f"./{module_name}.py:agent"},
                "env": {},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return destination


def _wait_until_ready(server: TestAgentServer) -> None:
    deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        if os.name == "nt":
            server.owned_processes = _extend_windows_process_tree(
                server.owned_processes
            )
        if server.process.poll() is not None:
            server.stop()
            raise RuntimeError(
                "Test Agent Server exited before readiness.\n"
                + _bounded_output(server.output_path)
            )
        try:
            request = Request(
                f"{server.url}/ok",
                headers={"Authorization": f"Bearer {server.ui_token}"},
            )
            with urlopen(request, timeout=0.25) as response:
                if response.status == 200:
                    return
        except (OSError, URLError):
            time.sleep(0.05)

    server.stop()
    raise TimeoutError(
        "Test Agent Server did not become ready before the deadline.\n"
        + _bounded_output(server.output_path)
    )


@contextlib.contextmanager
def running_agent_server(
    application_dir: Path,
    *,
    project_root: Path,
    config_name: str = "langgraph.json",
    extra_env: Mapping[str, str] | None = None,
) -> Iterator[TestAgentServer]:
    port = _reserve_loopback_port()
    output_path = application_dir / f"agent-server-{port}.log"
    output_stream = output_path.open("wb")
    internal_token = secrets.token_urlsafe(32)
    ui_token = secrets.token_urlsafe(32)
    control_token = secrets.token_urlsafe(32)
    creation_flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    executable_name = "langgraph.exe" if os.name == "nt" else "langgraph"
    langgraph_executable = project_root / ".venv" / (
        Path("Scripts") if os.name == "nt" else Path("bin")
    ) / executable_name
    if not langgraph_executable.is_file():
        resolved = shutil.which("langgraph")
        if resolved is None:
            raise FileNotFoundError("The LangGraph CLI executable is unavailable.")
        langgraph_executable = Path(resolved)
    environment = {
        **os.environ,
        "LANGSMITH_TRACING": "false",
        "PHASE0_INTERNAL_TOKEN": internal_token,
        "PHASE0_UI_TOKEN": ui_token,
        "PHASE0_CONTROL_TOKEN": control_token,
        "PHASE0_AGENT_SERVER_URL": f"http://127.0.0.1:{port}",
        "AGENT_SERVER_UI_TOKEN": ui_token,
        "AGENT_SERVER_URL": f"http://127.0.0.1:{port}",
        **dict(extra_env or {}),
    }
    process = subprocess.Popen(
        [
            str(langgraph_executable),
            "dev",
            "--config",
            config_name,
            "--no-browser",
            "--no-reload",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=application_dir,
        env=environment,
        stdin=subprocess.DEVNULL,
        stdout=output_stream,
        stderr=subprocess.STDOUT,
        creationflags=creation_flags,
        start_new_session=os.name != "nt",
    )
    server = TestAgentServer(
        process=process,
        port=port,
        url=f"http://127.0.0.1:{port}",
        output_path=output_path,
        internal_token=internal_token,
        ui_token=ui_token,
        control_token=control_token,
        output_stream=output_stream,
    )
    try:
        if os.name == "nt":
            server.owned_processes = _capture_windows_process_tree(process.pid)
        _wait_until_ready(server)
        yield server
    finally:
        server.stop()


def run_owned_test_command(
    args: list[str],
    *,
    cwd: Path,
    env: Mapping[str, str],
    timeout: float,
    inherit_environment: bool = True,
) -> int:
    if os.name == "nt":
        from tests.support.windows_job import run_in_job

        return run_in_job(args, cwd=cwd, env={**(os.environ if inherit_environment else {}), **dict(env)}, timeout=timeout)
    creation_flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    process = subprocess.Popen(
        args,
        cwd=cwd,
        env={**(os.environ if inherit_environment else {}), **dict(env)},
        stdin=subprocess.DEVNULL,
        creationflags=creation_flags,
        start_new_session=os.name != "nt",
    )
    owned_processes: tuple[_OwnedProcess, ...] = ()
    try:
        if os.name == "nt":
            try:
                owned_processes = _capture_windows_process_tree(
                    process.pid, allow_exited_root=True
                )
            except RuntimeError:
                if process.poll() is None:
                    raise
            deadline = time.monotonic() + timeout
            while True:
                owned_processes = _extend_windows_process_tree(owned_processes)
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(process.args, timeout)
                try:
                    return process.wait(timeout=min(0.05, remaining))
                except subprocess.TimeoutExpired:
                    continue
        return process.wait(timeout=timeout)
    except subprocess.TimeoutExpired as error:
        raise TimeoutError(f"Test-owned command timed out after {timeout}s.") from error
    finally:
        if os.name == "nt":
            owned_processes = _extend_windows_process_tree(owned_processes)
        _stop_process_tree(
            process,
            port=None,
            owned_processes=owned_processes,
        )
