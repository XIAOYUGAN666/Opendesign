from __future__ import annotations

import contextlib
import ctypes
import errno
import json
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import time
from collections.abc import Iterator, Mapping
from ctypes import wintypes
from dataclasses import dataclass, field
from http.client import HTTPException
from pathlib import Path
from typing import BinaryIO
from urllib.error import URLError
from urllib.request import Request, urlopen

STARTUP_TIMEOUT_SECONDS = 30.0
STOP_TIMEOUT_SECONDS = 5.0
CIM_QUERY_TIMEOUT_SECONDS = 20.0
MAX_DIAGNOSTIC_LINES = 80


@dataclass(frozen=True)
class _OwnedProcess:
    pid: int
    parent_pid: int
    name: str
    command_line: str
    creation_time: int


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
            creation_time=int(row["CreationTime"]),
        )
        for row in rows
        if type(row.get("CreationTime")) is int and row["CreationTime"] > 0
    ]


def _run_windows_process_query(script: str) -> list[_OwnedProcess]:
    # A hidden runner has no inherited console code page. Match the explicit
    # decoder without losing non-ASCII process identities during ownership checks.
    script = (
        "[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false); " + script
    )
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", script],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=CIM_QUERY_TIMEOUT_SECONDS,
    )
    return _decode_windows_process_rows(result.stdout)


def _windows_process_rows(wql_filter: str) -> list[_OwnedProcess]:
    return _run_windows_process_query(
        "$rows = Get-CimInstance Win32_Process -Filter '"
        + wql_filter
        + "' | Where-Object { $_.CreationDate -is [datetime] } | Select-Object ProcessId, ParentProcessId, Name, CommandLine, "
        + "@{Name='CreationTime';Expression={$_.CreationDate.ToFileTimeUtc()}}; "
        + "if ($rows) { $rows | ConvertTo-Json -Compress }"
    )


def _all_windows_process_rows() -> list[_OwnedProcess]:
    return _run_windows_process_query(
        "$rows = Get-CimInstance Win32_Process | Where-Object { $_.CreationDate -is [datetime] } | "
        + "Select-Object ProcessId, ParentProcessId, Name, CommandLine, "
        + "@{Name='CreationTime';Expression={$_.CreationDate.ToFileTimeUtc()}}; "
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
    process: subprocess.Popen[bytes], *, allow_exited_root: bool = False
) -> tuple[_OwnedProcess, ...]:
    # Popen retains the handle to the process we created, even after it exits.
    creation_time = _windows_creation_time(_windows_kernel(), int(process._handle))
    rows = _all_windows_process_rows()
    rows_by_pid = {row.pid: row for row in rows}
    root = rows_by_pid.get(process.pid)
    if root is None or root.creation_time != creation_time:
        if not allow_exited_root:
            raise RuntimeError(
                "Test-owned root process disappeared before tree capture."
            )
        return ()
    return _extend_windows_process_tree((root,))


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
        and observed.creation_time == row.creation_time
    ]


def _extend_windows_process_tree(
    expected: tuple[_OwnedProcess, ...],
) -> tuple[_OwnedProcess, ...]:
    captured = {row.pid: row for row in expected}
    if not captured:
        return ()
    rows = _all_windows_process_rows()
    current = {row.pid: row for row in rows}
    children = _children_by_parent(rows)
    pending = list(captured)
    while pending:
        parent_pid = pending.pop()
        parent = captured[parent_pid]
        if current.get(parent_pid) != parent:
            continue
        for child in children.get(parent_pid, []):
            if child.pid in captured or child.creation_time < parent.creation_time:
                continue
            captured[child.pid] = child
            pending.append(child.pid)
    return tuple(captured.values())


def _port_accepts_connections(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as connection:
        connection.settimeout(0.1)
        return connection.connect_ex(("127.0.0.1", port)) == 0


def _windows_unavailable_tcp_ranges() -> tuple[tuple[int, int], ...]:
    def query(kind: str) -> str:
        return subprocess.run(
            ["netsh.exe", "interface", "ipv4", "show", kind, "protocol=tcp"],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=STOP_TIMEOUT_SECONDS,
            creationflags=subprocess.CREATE_NO_WINDOW,
        ).stdout

    dynamic = [
        int(value)
        for value in re.findall(
            r":\s*(\d+)\s*$", query("dynamicportrange"), re.MULTILINE
        )
    ]
    if (
        len(dynamic) != 2
        or dynamic[0] < 1
        or dynamic[1] < 1
        or dynamic[0] + dynamic[1] - 1 > 65535
    ):
        raise RuntimeError("Cannot determine Windows dynamic TCP port range.")
    excluded = query("excludedportrange")
    if not re.search(r"^-{3,}", excluded, re.MULTILINE):
        raise RuntimeError("Cannot determine Windows excluded TCP port ranges.")
    ranges = [(dynamic[0], dynamic[0] + dynamic[1] - 1)]
    for start_text, end_text in re.findall(
        r"^\s*(\d+)\s+(\d+)\s*\*?\s*$", excluded, re.MULTILINE
    ):
        start, end = int(start_text), int(end_text)
        if not 1 <= start <= end <= 65535:
            raise RuntimeError("Invalid Windows excluded TCP port range.")
        ranges.append((start, end))
    return tuple(ranges)


def _reserve_loopback_port() -> int:
    if os.name != "nt":
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind(("127.0.0.1", 0))
            return int(listener.getsockname()[1])

    unavailable = _windows_unavailable_tcp_ranges()
    candidates = [
        port
        for port in range(1024, 65536)
        if not any(start <= port <= end for start, end in unavailable)
    ]
    if not candidates:
        raise RuntimeError("No eligible Windows TCP port for a test server.")
    offset = secrets.randbelow(len(candidates))
    for index in range(len(candidates)):
        port = candidates[(offset + index) % len(candidates)]
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            # Windows REUSEADDR may steal another listener's address. Probe with
            # exclusive ownership, outside outbound allocation/excluded ranges.
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            try:
                listener.bind(("127.0.0.1", port))
                listener.listen(1)
            except OSError as error:
                if error.errno not in {errno.EACCES, errno.EADDRINUSE, 10013, 10048}:
                    raise
                continue
            # The CLI accepts only a numeric port, not this socket. This probe
            # cannot promise atomic handoff; a later child bind failure surfaces.
            return port
    raise RuntimeError("No bindable Windows TCP port for a test server.")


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


def _windows_kernel():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    signatures = {
        "OpenProcess": (
            [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD],
            wintypes.HANDLE,
        ),
        "GetProcessId": ([wintypes.HANDLE], wintypes.DWORD),
        "GetProcessTimes": (
            [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4,
            wintypes.BOOL,
        ),
        "TerminateProcess": ([wintypes.HANDLE, wintypes.UINT], wintypes.BOOL),
        "CloseHandle": ([wintypes.HANDLE], wintypes.BOOL),
    }
    for name, (arguments, result) in signatures.items():
        function = getattr(kernel, name)
        function.argtypes, function.restype = arguments, result
    return kernel


def _windows_creation_time(kernel, handle: int) -> int:
    creation, exit_time, kernel_time, user_time = (
        wintypes.FILETIME() for _ in range(4)
    )
    if not kernel.GetProcessTimes(
        handle,
        ctypes.byref(creation),
        ctypes.byref(exit_time),
        ctypes.byref(kernel_time),
        ctypes.byref(user_time),
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    # CIM datetime has microsecond precision; normalize the native 100 ns clock.
    return ((creation.dwHighDateTime << 32) | creation.dwLowDateTime) // 10 * 10


def _force_owned_windows_processes(alive: list[_OwnedProcess]) -> None:
    kernel = _windows_kernel()
    for row in alive:
        handle = kernel.OpenProcess(0x1000 | 0x0001, False, row.pid)
        if not handle:
            error = ctypes.get_last_error()
            if error == 87:  # ERROR_INVALID_PARAMETER: process has already exited.
                continue
            raise ctypes.WinError(error)
        try:
            if _windows_creation_time(kernel, handle) != row.creation_time:
                continue
            if not kernel.TerminateProcess(handle, 1):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            kernel.CloseHandle(handle)


def _signal_owned_windows_root(
    process: subprocess.Popen[bytes], owned_processes: tuple[_OwnedProcess, ...]
) -> None:
    original_handle = getattr(process, "_handle", None)
    root = next((row for row in owned_processes if row.pid == process.pid), None)
    if original_handle is None or root is None:
        return
    kernel = _windows_kernel()
    handle_pid = kernel.GetProcessId(int(original_handle))
    if not handle_pid:
        raise ctypes.WinError(ctypes.get_last_error())
    if handle_pid != process.pid:
        return
    if _windows_creation_time(kernel, int(original_handle)) != root.creation_time:
        return
    if process.poll() is not None:
        return
    # The original Popen handle remains open across this signal, retaining the
    # process object and PID. Only our CREATE_NEW_PROCESS_GROUP root is signalled;
    # descendants discovered via CIM never supply a console group ID.
    # https://devblogs.microsoft.com/oldnewthing/20110107-00/?p=11803/
    process.send_signal(signal.CTRL_BREAK_EVENT)


def _terminate_owned_windows_root(process: subprocess.Popen[bytes]) -> None:
    # This handle is independent of CIM/tree discovery and belongs to our Popen.
    original_handle = getattr(process, "_handle", None)
    if original_handle is None:
        raise RuntimeError("Cannot verify test-owned root without its original handle.")
    kernel = _windows_kernel()
    handle_pid = kernel.GetProcessId(int(original_handle))
    if not handle_pid:
        raise ctypes.WinError(ctypes.get_last_error())
    if handle_pid != process.pid:
        raise RuntimeError("Original test-owned root handle has a different PID.")
    _windows_creation_time(kernel, int(original_handle))
    if process.poll() is None and not kernel.TerminateProcess(int(original_handle), 1):
        raise ctypes.WinError(ctypes.get_last_error())
    process.wait(timeout=STOP_TIMEOUT_SECONDS)


def _stop_process_tree(
    process: subprocess.Popen[bytes],
    *,
    port: int | None,
    owned_processes: tuple[_OwnedProcess, ...],
) -> None:
    if os.name == "nt":
        if not owned_processes:
            _terminate_owned_windows_root(process)
            raise RuntimeError(
                "Test-owned process tree capture is incomplete; root stopped, "
                "descendant cleanup is unknown."
            )
        try:
            tracked = _extend_windows_process_tree(owned_processes)
            _signal_owned_windows_root(process, owned_processes)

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
            process.wait(timeout=STOP_TIMEOUT_SECONDS)
        except BaseException:
            _terminate_owned_windows_root(process)
            raise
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
    internal_token: str = field(repr=False)
    ui_token: str = field(repr=False)
    control_token: str = field(repr=False)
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


def wait_for_fixture_checkpoint(
    server: TestAgentServer,
    checkpoint_id: str,
    *,
    blob_markers: tuple[bytes, ...],
    write_markers: tuple[bytes, ...] = (),
) -> None:
    """Wait for this disposable fixture's actual dev flush, not just shard 1.

    The local runtime commits its checkpoint and channel shards separately.
    Logical sync durability and a thread ID in shard 1 are not a disk-copy
    barrier. Never use this test helper to inspect application-owned state.
    """
    if not checkpoint_id or not blob_markers:
        raise ValueError("explicit fixture checkpoint and channel markers required")
    directory = server.output_path.parent / ".langgraph_api"
    deadline = time.monotonic() + 25
    while True:
        try:
            storage = (directory / ".langgraph_checkpoint.1.pckl").read_bytes()
            blobs = (directory / ".langgraph_checkpoint.3.pckl").read_bytes()
            writes = (directory / ".langgraph_checkpoint.2.pckl").read_bytes()
            if (
                checkpoint_id.encode() in storage
                and all(marker in blobs for marker in blob_markers)
                and all(marker in writes for marker in write_markers)
            ):
                return
        except FileNotFoundError:
            pass
        if time.monotonic() >= deadline:
            raise AssertionError("test-owned checkpoint/channel flush did not complete")
        time.sleep(0.1)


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
        except (OSError, URLError, HTTPException):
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
    workspace_root: Path,
    config_name: str = "langgraph.json",
    extra_env: Mapping[str, str] | None = None,
    jobs_per_worker: int | None = None,
) -> Iterator[TestAgentServer]:
    port = _reserve_loopback_port()
    output_path = application_dir / f"agent-server-{port}.log"
    output_stream = output_path.open("wb")
    internal_token = secrets.token_urlsafe(32)
    ui_token = secrets.token_urlsafe(32)
    control_token = secrets.token_urlsafe(32)
    creation_flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    executable_name = "langgraph.exe" if os.name == "nt" else "langgraph"
    langgraph_executable = (
        workspace_root
        / ".venv"
        / (Path("Scripts") if os.name == "nt" else Path("bin"))
        / executable_name
    )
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
        "AGENT_SERVER_RUNTIME_TOKEN": internal_token,
        "AGENT_SERVER_CONTROL_TOKEN": control_token,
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
            *(
                ["--n-jobs-per-worker", str(jobs_per_worker)]
                if jobs_per_worker is not None
                else []
            ),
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
            server.owned_processes = _capture_windows_process_tree(process)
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

        return run_in_job(
            args,
            cwd=cwd,
            env={**(os.environ if inherit_environment else {}), **dict(env)},
            timeout=timeout,
        )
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
                    process, allow_exited_root=True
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
