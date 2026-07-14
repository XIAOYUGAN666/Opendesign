from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import pytest

from dlubal_rfem_mcp.script_runner import (
    ExecutionGate,
    RfemBusy,
    RfemScriptRunner,
    ScriptExecutionResult,
    ScriptRejected,
    ScriptTimedOut,
    UserScriptError,
    WorkerProcessResult,
    WorkerProtocolError,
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
