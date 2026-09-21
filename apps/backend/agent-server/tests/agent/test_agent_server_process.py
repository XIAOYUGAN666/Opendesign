from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests.support.agent_server_process import (
    _OwnedProcess,
    _run_windows_process_query,
    run_owned_test_command,
)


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
                    f"Get-CimInstance Win32_Process -Filter 'ProcessId = {pid}' | "
                    "Select-Object -ExpandProperty ProcessId",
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


def test_windows_process_query_uses_ascii_transport_for_unicode_command_lines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command_line = r"C:\工程\Rhino.exe"
    rows = [
        {
            "ProcessId": 123,
            "ParentProcessId": 45,
            "Name": "Rhino.exe",
            "CommandLine": command_line,
        }
    ]
    payload = base64.b64encode(
        json.dumps(rows, ensure_ascii=False).encode("utf-8")
    )
    calls: list[tuple[list[str], dict[str, object]]] = []

    def fake_run(
        command: list[str], **kwargs: object
    ) -> subprocess.CompletedProcess[bytes]:
        calls.append((command, kwargs))
        return subprocess.CompletedProcess(command, 0, payload, b"")

    monkeypatch.setattr(subprocess, "run", fake_run)

    result = _run_windows_process_query("$rows = Get-CimInstance Win32_Process")

    assert result == [_OwnedProcess(123, 45, "Rhino.exe", command_line)]
    assert "ToBase64String" in calls[0][0][-1]
    assert "text" not in calls[0][1]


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


def test_owned_command_timeout_cleans_descendants(tmp_path: Path) -> None:
    pid_path = tmp_path / "child.pid"

    with pytest.raises(TimeoutError, match="timed out"):
        run_owned_test_command(
            [
                sys.executable,
                "-c",
                _child_spawning_script(pid_path, sleep_seconds=60),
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

    def interrupt_once(self: subprocess.Popen[bytes], timeout: float | None = None) -> int:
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
