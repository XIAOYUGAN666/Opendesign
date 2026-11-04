from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests.support.agent_server_process import run_owned_test_command


@pytest.mark.skipif(os.name != "nt", reason="Windows process query encoding")
def test_windows_process_query_preserves_unicode_identity() -> None:
    from tests.support import agent_server_process as helper

    rows = helper._run_windows_process_query(
        "@{ProcessId=101;ParentProcessId=1;CreationTime=100;"
        "Name=([string][char]0x6D4B+[char]0x8BD5+'.exe');"
        "CommandLine=([string][char]0x6D4B+[char]0x8BD5+' owned.py')} | "
        "ConvertTo-Json -Compress"
    )

    assert len(rows) == 1
    assert rows[0].name == "测试.exe"
    assert rows[0].command_line == "测试 owned.py"
    assert rows[0].creation_time == 100


def _child_spawning_script(pid_path: Path, *, sleep_seconds: float) -> str:
    return (
        "import pathlib, subprocess, sys, time; "
        "child = subprocess.Popen([sys.executable, '-c', "
        "'import time; time.sleep(60)']); "
        f"pathlib.Path({str(pid_path)!r}).write_text(str(child.pid)); "
        f"time.sleep({sleep_seconds!r})"
    )


def _wait_until_pid_is_gone(pid: int) -> None:
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if os.name == "nt":
            result = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-Command",
                    (
                        f"Get-CimInstance Win32_Process -Filter 'ProcessId = {pid}' | "
                        "Select-Object -ExpandProperty ProcessId"
                    ),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            if not result.stdout.strip():
                return
        else:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return
        time.sleep(0.05)
    raise AssertionError(f"Owned child process {pid} remained alive.")


def test_owned_command_returns_a_successful_exit_code(tmp_path: Path) -> None:
    pid_path = tmp_path / "child.pid"

    exit_code = run_owned_test_command(
        [sys.executable, "-c", _child_spawning_script(pid_path, sleep_seconds=2)],
        cwd=tmp_path,
        env={},
        timeout=5,
    )

    assert exit_code == 0
    _wait_until_pid_is_gone(int(pid_path.read_text(encoding="utf-8")))


def _windows_row(pid: int, parent: int, created: int):
    import json

    from tests.support import agent_server_process as helper

    return helper._decode_windows_process_rows(
        json.dumps(
            {
                "ProcessId": pid,
                "ParentProcessId": parent,
                "Name": "python.exe",
                "CommandLine": "python owned.py",
                "CreationTime": created,
            }
        )
    )[0]


@pytest.mark.skipif(os.name != "nt", reason="Windows console signal contract")
@pytest.mark.parametrize(
    "identity",
    ["exact", "wrong_pid", "wrong_creation", "exited", "no_handle", "no_root"],
)
def test_windows_graceful_stop_signals_only_original_live_root_handle(
    monkeypatch: pytest.MonkeyPatch,
    identity: str,
) -> None:
    from tests.support import agent_server_process as helper

    signals = []

    class Process:
        pid = 101
        _handle = 999

        def poll(self):
            return 0 if identity == "exited" else None

        def send_signal(self, event):
            signals.append((self._handle, event))

        def wait(self, **_):
            return 0

    class Kernel:
        def GetProcessId(self, handle):
            return 202 if identity == "wrong_pid" else 101

        def GetProcessTimes(self, handle, created, *_):
            created._obj.dwLowDateTime = 200 if identity == "wrong_creation" else 100
            created._obj.dwHighDateTime = 0
            return 1

        def TerminateProcess(self, handle, code):
            return 1

    process = Process()
    if identity == "no_handle":
        process._handle = None
    roots = () if identity == "no_root" else (_windows_row(101, 1, 100),)
    monkeypatch.setattr(helper, "_windows_kernel", lambda: Kernel())
    monkeypatch.setattr(helper, "_extend_windows_process_tree", lambda rows: rows)
    monkeypatch.setattr(helper, "_force_owned_windows_processes", lambda rows: None)
    monkeypatch.setattr(
        helper, "_wait_for_windows_process_tree", lambda rows, **_: (rows, [])
    )

    if identity == "no_root":
        with pytest.raises(RuntimeError, match="descendant.*unknown"):
            helper._stop_process_tree(process, port=None, owned_processes=roots)
    else:
        helper._stop_process_tree(process, port=None, owned_processes=roots)

    assert signals == (
        [(999, helper.signal.CTRL_BREAK_EVENT)] if identity == "exact" else []
    )
    assert process._handle == (None if identity == "no_handle" else 999)


@pytest.mark.skipif(os.name != "nt", reason="Windows handle cleanup contract")
@pytest.mark.parametrize("capture_query", [1, 2])
def test_windows_capture_failure_stops_original_root_and_reports_unknown_tree(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capture_query: int,
) -> None:
    from tests.support import agent_server_process as helper

    terminated = []
    queries = 0

    class Process:
        pid = 101
        _handle = 999

        def poll(self):
            return 1 if terminated else None

        def wait(self, **_):
            if not terminated:
                raise subprocess.TimeoutExpired("fake-owned-root", 0.1)
            return 1

        def send_signal(self, event):
            pytest.fail("A root without captured ownership must not receive a signal")

    class Kernel:
        def GetProcessId(self, handle):
            return 101

        def GetProcessTimes(self, handle, created, *_):
            created._obj.dwLowDateTime = 100
            created._obj.dwHighDateTime = 0
            return 1

        def TerminateProcess(self, handle, code):
            terminated.append(handle)
            return 1

    def rows():
        nonlocal queries
        queries += 1
        if queries == capture_query:
            raise TimeoutError("CIM capture query failed")
        return [_windows_row(101, 1, 100)]

    executable = tmp_path / ".venv" / "Scripts" / "langgraph.exe"
    executable.parent.mkdir(parents=True)
    executable.touch()
    monkeypatch.setattr(helper, "_windows_kernel", lambda: Kernel())
    monkeypatch.setattr(helper, "_all_windows_process_rows", rows)
    monkeypatch.setattr(helper, "_port_accepts_connections", lambda _: False)
    # This case tests root ownership after a fake Popen failure, not netsh.
    monkeypatch.setattr(helper, "_reserve_loopback_port", lambda: 32123)
    monkeypatch.setattr(helper.subprocess, "Popen", lambda *_, **__: Process())

    with (
        pytest.raises(RuntimeError, match="descendant.*unknown") as failure,
        helper.running_agent_server(tmp_path, workspace_root=tmp_path),
    ):
        pytest.fail("Capture failure must prevent readiness")

    assert isinstance(failure.value.__context__, TimeoutError)
    assert "CIM capture query failed" in str(failure.value.__context__)
    assert terminated == [999]


def test_server_failed_stop_remains_retryable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.support import agent_server_process as helper

    calls = []

    def stop(*_, **__):
        calls.append(True)
        if len(calls) == 1:
            raise TimeoutError("cleanup failed")

    monkeypatch.setattr(helper, "_stop_process_tree", stop)
    server = helper.TestAgentServer(
        process=None,
        port=101,
        url="http://127.0.0.1:101",
        output_path=tmp_path / "output",
        internal_token="fixture",
        ui_token="fixture",
        control_token="fixture",
        output_stream=(tmp_path / "output").open("wb"),
    )
    with pytest.raises(TimeoutError, match="cleanup failed"):
        server.stop()
    assert not server._stopped

    server.stop()
    assert server._stopped
    assert len(calls) == 2


@pytest.mark.skipif(os.name != "nt", reason="Windows handle cleanup contract")
def test_windows_live_root_wait_timeout_is_not_suppressed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    from tests.support import agent_server_process as helper

    terminated = []

    def wait(**_):
        if not terminated:
            raise subprocess.TimeoutExpired("fake-owned-root", 0.1)
        return 1

    process = SimpleNamespace(pid=101, _handle=999, poll=lambda: None, wait=wait)
    kernel = SimpleNamespace(
        GetProcessId=lambda _: 101,
        TerminateProcess=lambda handle, _: terminated.append(handle) or 1,
    )
    monkeypatch.setattr(helper, "_windows_kernel", lambda: kernel)
    monkeypatch.setattr(helper, "_windows_creation_time", lambda *_: 100)
    monkeypatch.setattr(helper, "_extend_windows_process_tree", lambda rows: rows)
    monkeypatch.setattr(helper, "_signal_owned_windows_root", lambda *_: None)
    monkeypatch.setattr(
        helper, "_wait_for_windows_process_tree", lambda rows, **_: (rows, [])
    )

    with pytest.raises(subprocess.TimeoutExpired):
        helper._stop_process_tree(
            process, port=None, owned_processes=(_windows_row(101, 1, 100),)
        )

    assert terminated == [999]


@pytest.mark.skipif(os.name != "nt", reason="Windows handle cleanup contract")
def test_windows_empty_capture_terminates_actual_owned_python_root(
    tmp_path: Path,
) -> None:
    from tests.support import agent_server_process as helper

    process = subprocess.Popen(
        [sys._base_executable, "-c", "import time; time.sleep(60)"],
        cwd=tmp_path,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
    )
    try:
        with pytest.raises(RuntimeError, match="descendant.*unknown"):
            helper._stop_process_tree(process, port=None, owned_processes=())
        assert process.poll() is not None
    finally:
        # Own actual Popen handle only: keep this regression safe if it fails.
        if process.poll() is None:
            process.kill()
        process.wait(timeout=5)


@pytest.mark.parametrize("parent_exists", [False, True])
def test_windows_tree_does_not_expand_missing_or_reused_parent(
    monkeypatch: pytest.MonkeyPatch,
    parent_exists: bool,
) -> None:
    from tests.support import agent_server_process as helper

    owned = _windows_row(101, 1, 100)
    current = [_windows_row(102, 101, 300)]
    if parent_exists:
        current.append(_windows_row(101, 1, 200))
    monkeypatch.setattr(helper, "_all_windows_process_rows", lambda: current)

    assert helper._extend_windows_process_tree((owned,)) == (owned,)


def test_windows_matching_rejects_same_command_with_different_creation_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.support import agent_server_process as helper

    owned = _windows_row(101, 1, 100)
    monkeypatch.setattr(
        helper, "_windows_process_rows", lambda _: [_windows_row(101, 1, 200)]
    )

    assert helper._matching_windows_processes((owned,)) == []


def test_windows_tree_rejects_child_predating_current_parent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.support import agent_server_process as helper

    owned = _windows_row(101, 1, 200)
    monkeypatch.setattr(
        helper,
        "_all_windows_process_rows",
        lambda: [owned, _windows_row(102, 101, 100)],
    )

    assert helper._extend_windows_process_tree((owned,)) == (owned,)


@pytest.mark.parametrize("root_exists", [False, True])
def test_windows_capture_rejects_missing_or_reused_owned_root(
    monkeypatch: pytest.MonkeyPatch,
    root_exists: bool,
) -> None:
    from tests.support import agent_server_process as helper

    class OwnedRoot:
        pid = 101
        _handle = 999

    class Kernel:
        def GetProcessTimes(self, handle, created, *_):
            created._obj.dwLowDateTime = 100
            created._obj.dwHighDateTime = 0
            return 1

    rows = [_windows_row(102, 101, 300)]
    if root_exists:
        rows.append(_windows_row(101, 1, 200))
    monkeypatch.setattr(helper, "_windows_kernel", lambda: Kernel(), raising=False)
    monkeypatch.setattr(helper, "_all_windows_process_rows", lambda: rows)

    assert (
        helper._capture_windows_process_tree(OwnedRoot(), allow_exited_root=True) == ()
    )


@pytest.mark.parametrize("handle_creation", [100, 200])
def test_windows_force_cleanup_terminates_only_the_verified_open_handle(
    monkeypatch: pytest.MonkeyPatch,
    handle_creation: int,
) -> None:
    from tests.support import agent_server_process as helper

    owned = _windows_row(101, 1, 100)
    terminated = []
    closed = []
    commands = []

    class Kernel:
        def OpenProcess(self, *_):
            return 999

        def GetProcessTimes(self, handle, created, *_):
            created._obj.dwLowDateTime = handle_creation
            created._obj.dwHighDateTime = 0
            return 1

        def TerminateProcess(self, handle, code):
            terminated.append(handle)
            return 1

        def CloseHandle(self, handle):
            closed.append(handle)
            return 1

    monkeypatch.setattr(helper, "_windows_kernel", lambda: Kernel(), raising=False)
    monkeypatch.setattr(helper, "_matching_windows_processes", lambda rows: list(rows))
    monkeypatch.setattr(
        helper.subprocess, "run", lambda args, **_: commands.append(args)
    )

    helper._force_owned_windows_processes([owned])

    assert terminated == ([999] if handle_creation == 100 else [])
    assert commands == []
    assert closed == [999]


def test_owned_command_timeout_cleans_descendants(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pid_path = tmp_path / "child.pid"
    if os.name == "nt":
        from tests.support import windows_job

        real_wait = windows_job.wait_process

        def wait_after_child_started(process: int, timeout: float) -> None:
            # Assert descendant cleanup, independently of interpreter startup speed.
            # The real command timeout and Job Object termination remain unchanged.
            deadline = time.monotonic() + 5
            while not pid_path.exists():
                if time.monotonic() >= deadline:
                    raise AssertionError("Test child did not start")
                time.sleep(0.01)
            assert timeout == 0.2
            real_wait(process, timeout)

        monkeypatch.setattr(windows_job, "wait_process", wait_after_child_started)

    with pytest.raises(TimeoutError, match="timed out"):
        run_owned_test_command(
            [
                sys.executable,
                "-c",
                ("import time; time.sleep(0.4); " if os.name == "nt" else "")
                + _child_spawning_script(pid_path, sleep_seconds=60),
            ],
            cwd=tmp_path,
            env={},
            timeout=0.2,
        )

    _wait_until_pid_is_gone(int(pid_path.read_text(encoding="utf-8")))


def test_owned_command_can_use_a_sanitized_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sentinel = "PHASE0_TEST_PARENT_ONLY"
    monkeypatch.setenv(sentinel, "not-for-child")
    environment = {
        name: value for name, value in os.environ.items() if name != sentinel
    }

    exit_code = run_owned_test_command(
        [
            sys.executable,
            "-c",
            "import os, sys; sys.exit(0 if os.getenv('PHASE0_TEST_PARENT_ONLY') is None else 1)",
        ],
        cwd=tmp_path,
        env=environment,
        timeout=5,
        inherit_environment=False,
    )

    assert exit_code == 0


def test_owned_command_interrupt_cleans_descendants(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pid_path = tmp_path / "child.pid"
    real_wait = subprocess.Popen.wait
    interrupted = False

    def interrupt_once(
        self: subprocess.Popen[bytes], timeout: float | None = None
    ) -> int:
        nonlocal interrupted
        if not interrupted and timeout is not None:
            interrupted = True
            raise KeyboardInterrupt
        return real_wait(self, timeout=timeout)

    monkeypatch.setattr(subprocess.Popen, "wait", interrupt_once)
    if os.name == "nt":
        from tests.support import windows_job

        def interrupt_job(_process: int, _timeout: float) -> None:
            deadline = time.monotonic() + 5
            while not pid_path.exists():
                if time.monotonic() >= deadline:
                    raise AssertionError("Test child did not start")
                time.sleep(0.01)
            raise KeyboardInterrupt

        monkeypatch.setattr(windows_job, "wait_process", interrupt_job)

    with pytest.raises(KeyboardInterrupt):
        run_owned_test_command(
            [
                sys.executable,
                "-c",
                _child_spawning_script(pid_path, sleep_seconds=60),
            ],
            cwd=tmp_path,
            env={},
            timeout=5,
        )

    _wait_until_pid_is_gone(int(pid_path.read_text(encoding="utf-8")))
