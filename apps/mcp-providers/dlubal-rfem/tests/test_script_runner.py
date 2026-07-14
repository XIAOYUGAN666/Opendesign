from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from io import BytesIO

import pytest

from dlubal_rfem_mcp.script_runner import (
    ExecutionGate,
    RfemBusy,
    RfemScriptRunner,
    ProductionWorkerLauncher,
    ScriptExecutionResult,
    ScriptRejected,
    ScriptTimedOut,
    UserScriptError,
    WorkerProcessResult,
    WorkerProtocolError,
    WorkerRequest,
    WorkerTerminationFailed,
)


@dataclass
class FakeLauncher:
    response: dict[str, object]
    calls: int = 0

    def run(self, request, *, deadline_monotonic, environment):
        del request, deadline_monotonic, environment
        self.calls += 1
        return WorkerProcessResult(
            returncode=0,
            stdout=json.dumps(self.response).encode("utf-8"),
            stderr=b"",
            stdout_truncated=False,
            stderr_truncated=False,
        )


def completed_response() -> dict[str, object]:
    return {
        "status": "completed",
        "stdout": "[Z-axis: UP, gravity_sign=-1]\\n42\\n",
        "stdoutTruncated": False,
        "orientation": "zUp",
        "warnings": [],
    }


def test_execute_returns_external_camel_case_result() -> None:
    runner = RfemScriptRunner(launcher=FakeLauncher(completed_response()))

    result = runner.execute("print(42)")

    assert isinstance(result, ScriptExecutionResult)
    assert result.model_dump(by_alias=True) == {
        "status": "completed",
        "stdout": "[Z-axis: UP, gravity_sign=-1]\\n42\\n",
        "stdoutTruncated": False,
        "durationMs": result.duration_ms,
        "orientation": "zUp",
        "warnings": [],
    }
    assert result.duration_ms >= 0


def test_validator_rejection_does_not_start_worker() -> None:
    launcher = FakeLauncher(completed_response())
    runner = RfemScriptRunner(launcher=launcher)

    with pytest.raises(ScriptRejected, match="open"):
        runner.execute("open('secret.txt')")

    assert launcher.calls == 0
    assert runner.gate.status == "idle"


def test_gate_rejects_second_execution_without_queueing() -> None:
    gate = ExecutionGate()
    assert gate.try_enter() is True
    runner = RfemScriptRunner(
        launcher=FakeLauncher(completed_response()),
        gate=gate,
    )

    with pytest.raises(RfemBusy):
        runner.execute("print(42)")

    assert gate.status == "busy"


def test_faulted_gate_rejects_all_future_execution() -> None:
    gate = ExecutionGate()
    gate.mark_faulted()
    runner = RfemScriptRunner(
        launcher=FakeLauncher(completed_response()),
        gate=gate,
    )

    with pytest.raises(WorkerTerminationFailed):
        runner.execute("print(42)")


@pytest.mark.parametrize(
    ("returncode", "stdout", "stdout_truncated"),
    [
        (1, b"untrusted process stderr", False),
        (0, b"", False),
        (0, b"not-json", False),
        (0, b"[]", False),
        (0, b'{"status":"completed"}', False),
        (0, json.dumps(completed_response()).encode("utf-8"), True),
    ],
)
def test_worker_protocol_failures_are_stable(
    returncode: int,
    stdout: bytes,
    stdout_truncated: bool,
) -> None:
    launcher = FakeLauncher(completed_response())
    launcher.response = completed_response()
    runner = RfemScriptRunner(launcher=launcher)

    class MalformedLauncher:
        def run(self, request, *, deadline_monotonic, environment):
            del request, deadline_monotonic, environment
            return WorkerProcessResult(
                returncode=returncode,
                stdout=stdout,
                stderr=b"untrusted process stderr",
                stdout_truncated=stdout_truncated,
                stderr_truncated=False,
            )

    runner.launcher = MalformedLauncher()
    with pytest.raises(WorkerProtocolError) as error:
        runner.execute("print(42)")

    assert str(error.value) == WorkerProtocolError.client_message


def test_worker_domain_error_is_typed() -> None:
    runner = RfemScriptRunner(
        launcher=FakeLauncher(
            {
                "status": "error",
                "code": "UserScriptError",
                "message": "line 1: division by zero",
            }
        )
    )

    with pytest.raises(UserScriptError, match="division by zero"):
        runner.execute("1 / 0")


class BlockingLauncher:
    def __init__(self) -> None:
        self.started = threading.Event()
        self.release = threading.Event()
        self.calls = 0

    def run(self, request, *, deadline_monotonic, environment):
        del request, deadline_monotonic, environment
        self.calls += 1
        self.started.set()
        assert self.release.wait(timeout=2)
        return WorkerProcessResult(
            returncode=0,
            stdout=json.dumps(completed_response()).encode("utf-8"),
            stderr=b"",
            stdout_truncated=False,
            stderr_truncated=False,
        )


def test_concurrent_execute_starts_exactly_one_worker() -> None:
    launcher = BlockingLauncher()
    runner = RfemScriptRunner(launcher=launcher)

    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(runner.execute, "print(1)")
        assert launcher.started.wait(timeout=2)
        with pytest.raises(RfemBusy):
            runner.execute("print(2)")
        launcher.release.set()
        assert first.result().status == "completed"

    assert launcher.calls == 1
    assert runner.gate.status == "idle"


def test_timeout_does_not_fault_gate() -> None:
    class TimeoutThenSuccessLauncher:
        def __init__(self) -> None:
            self.calls = 0

        def run(self, request, *, deadline_monotonic, environment):
            del request, deadline_monotonic, environment
            self.calls += 1
            if self.calls == 1:
                raise ScriptTimedOut(ScriptTimedOut.client_message)
            return WorkerProcessResult(
                returncode=0,
                stdout=json.dumps(completed_response()).encode("utf-8"),
                stderr=b"",
                stdout_truncated=False,
                stderr_truncated=False,
            )

    runner = RfemScriptRunner(launcher=TimeoutThenSuccessLauncher())

    with pytest.raises(ScriptTimedOut):
        runner.execute("print(1)")

    assert runner.gate.status == "idle"
    assert runner.execute("print(2)").status == "completed"


def process_exists(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def test_launcher_drains_large_stderr_without_deadlock() -> None:
    command = (
        sys.executable,
        "-c",
        "import json,sys; sys.stdin.read(); sys.stderr.write('x' * 200000); "
        "print(json.dumps({'status':'completed','stdout':'ok','stdoutTruncated':False,"
        "'orientation':'zUp','warnings':[]}))",
    )
    launcher = ProductionWorkerLauncher(command=command)
    parent_stdout = sys.stdout

    result = launcher.run(
        WorkerRequest(code="print(1)"),
        deadline_monotonic=time.monotonic() + 5,
        environment=os.environ.copy(),
    )

    assert result.returncode == 0
    assert result.stderr_truncated is True
    assert len(result.stderr) == 65_536
    assert sys.stdout is parent_stdout


def test_timeout_is_reported_only_after_child_is_reaped() -> None:
    launcher = ProductionWorkerLauncher(
        command=(sys.executable, "-c", "import sys,time; sys.stdin.read(); time.sleep(30)")
    )
    parent_stdout = sys.stdout

    with pytest.raises(ScriptTimedOut):
        launcher.run(
            WorkerRequest(code="print(1)"),
            deadline_monotonic=time.monotonic() + 0.1,
            environment=os.environ.copy(),
        )

    assert launcher.last_pid is not None
    assert process_exists(launcher.last_pid) is False
    assert sys.stdout is parent_stdout


def test_control_token_is_removed_from_worker_environment() -> None:
    command = (
        sys.executable,
        "-c",
        "import json,os,sys; sys.stdin.read(); print(json.dumps({"
        "'status':'completed','stdout':os.getenv('OPENDESIGN_MCP_CONTROL_TOKEN','missing'),"
        "'stdoutTruncated':False,'orientation':'zUp','warnings':[]}))",
    )
    runner = RfemScriptRunner(launcher=ProductionWorkerLauncher(command=command))
    previous = os.environ.get("OPENDESIGN_MCP_CONTROL_TOKEN")
    os.environ["OPENDESIGN_MCP_CONTROL_TOKEN"] = "must-not-cross-worker-boundary"
    try:
        result = runner.execute("print(1)")
    finally:
        if previous is None:
            os.environ.pop("OPENDESIGN_MCP_CONTROL_TOKEN", None)
        else:
            os.environ["OPENDESIGN_MCP_CONTROL_TOKEN"] = previous

    assert result.stdout == "missing"


class NeverReapedProcess:
    def __init__(self) -> None:
        self.pid = 12345
        self.stdin = BytesIO()
        self.stdout = BytesIO()
        self.stderr = BytesIO()
        self.returncode = None
        self.terminate_calls = 0
        self.kill_calls = 0

    def wait(self, timeout: float | None = None) -> int:
        raise subprocess.TimeoutExpired("worker", timeout)

    def poll(self) -> None:
        return None

    def terminate(self) -> None:
        self.terminate_calls += 1

    def kill(self) -> None:
        self.kill_calls += 1


def test_unreaped_worker_faults_the_gate() -> None:
    process = NeverReapedProcess()
    launcher = ProductionWorkerLauncher(popen_factory=lambda *args, **kwargs: process)
    runner = RfemScriptRunner(launcher=launcher)

    with pytest.raises(WorkerTerminationFailed):
        runner.execute("print(1)")

    assert process.terminate_calls == 1
    assert process.kill_calls == 1
    assert runner.gate.status == "faulted"
    with pytest.raises(WorkerTerminationFailed):
        runner.execute("print(2)")
