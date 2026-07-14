"""Contracts and orchestration for bounded RFEM script execution.

The AST check is an input validator only.  The production process boundary is
provided by ``ProductionWorkerLauncher`` in the next implementation step.
"""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .sandbox import validate_code_ast

SCRIPT_TIMEOUT_SECONDS = 120.0
SCRIPT_STDOUT_LIMIT = 262_144
WORKER_STDERR_LIMIT = 65_536


class ScriptExecutionResult(BaseModel):
    """The successful, stable result returned by ``run_rfem_script``."""

    model_config = ConfigDict(populate_by_name=True)

    status: Literal["completed"] = "completed"
    stdout: str
    stdout_truncated: bool = Field(alias="stdoutTruncated")
    duration_ms: int = Field(alias="durationMs", ge=0)
    orientation: Literal["zUp", "zDown"]
    warnings: list[Literal["connectionCleanupFailed"]]


class WorkerSuccessPayload(BaseModel):
    """The JSON response the worker emits on a successful script run."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    status: Literal["completed"]
    stdout: str
    stdout_truncated: bool = Field(alias="stdoutTruncated")
    orientation: Literal["zUp", "zDown"]
    warnings: list[Literal["connectionCleanupFailed"]]


class WorkerErrorPayload(BaseModel):
    """The restricted error protocol emitted by a worker."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["error"]
    code: Literal["RfemUnavailable", "OrientationUnavailable", "UserScriptError"]
    message: str = Field(max_length=2048)


class WorkerRequest(BaseModel):
    """The request sent from the provider process to its private worker."""

    model_config = ConfigDict(extra="forbid")

    code: str


@dataclass(frozen=True)
class WorkerProcessResult:
    """Bounded output captured from a completed worker process."""

    returncode: int
    stdout: bytes
    stderr: bytes
    stdout_truncated: bool
    stderr_truncated: bool


class RfemMcpError(RuntimeError):
    """Base class for stable errors suitable for the MCP adapter."""

    client_message = "RFEM MCP operation failed"


class ScriptRejected(RfemMcpError):
    """The source code did not pass the pre-execution input validator."""


class RfemBusy(RfemMcpError):
    client_message = "RFEM is executing another script; retry later."


class RfemUnavailable(RfemMcpError):
    client_message = "RFEM is unavailable; check that RFEM 6 is running and its API is configured."


class OrientationUnavailable(RfemMcpError):
    client_message = "Unable to determine RFEM global axes; the script was not executed."


class ScriptTimedOut(RfemMcpError):
    client_message = "The RFEM script exceeded 120 seconds and its worker was terminated."


class UserScriptError(RfemMcpError):
    """The user-provided RFEM script raised an exception."""


class WorkerProtocolError(RfemMcpError):
    client_message = "RFEM script worker failed."


class WorkerTerminationFailed(RfemMcpError):
    client_message = "RFEM script worker could not be terminated; restart the provider."


class WorkerLauncher(Protocol):
    """Internal process-launch seam; never exposed as an MCP tool schema."""

    def run(
        self,
        request: WorkerRequest,
        *,
        deadline_monotonic: float,
        environment: Mapping[str, str],
    ) -> WorkerProcessResult:
        """Run one worker request, returning only bounded and reaped output."""
        raise NotImplementedError


class ExecutionGate:
    """Single-flight gate for RFEM's process-global automation API."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._status: Literal["idle", "busy", "faulted"] = "idle"

    @property
    def status(self) -> Literal["idle", "busy", "faulted"]:
        with self._lock:
            return self._status

    def try_enter(self) -> bool:
        with self._lock:
            if self._status != "idle":
                return False
            self._status = "busy"
            return True

    def mark_completed(self) -> None:
        with self._lock:
            if self._status != "faulted":
                self._status = "idle"

    def mark_faulted(self) -> None:
        with self._lock:
            self._status = "faulted"


ERROR_TYPES: dict[str, type[RfemMcpError]] = {
    "RfemUnavailable": RfemUnavailable,
    "OrientationUnavailable": OrientationUnavailable,
    "UserScriptError": UserScriptError,
}


class RfemScriptRunner:
    """Validate source, run one bounded worker, and decode its stable protocol."""

    def __init__(
        self,
        *,
        launcher: WorkerLauncher,
        gate: ExecutionGate | None = None,
        timeout_seconds: float = SCRIPT_TIMEOUT_SECONDS,
    ) -> None:
        self.launcher = launcher
        self.gate = gate or ExecutionGate()
        self.timeout_seconds = timeout_seconds

    def execute(self, code: str) -> ScriptExecutionResult:
        """Run a validated script without queueing concurrent RFEM access."""
        if self.gate.status == "faulted":
            raise WorkerTerminationFailed(WorkerTerminationFailed.client_message)
        if not self.gate.try_enter():
            raise RfemBusy(RfemBusy.client_message)

        started = time.monotonic()
        completed = False
        try:
            rejection = validate_code_ast(
                code,
                available_objects=(
                    "app, rfem, common, math, z_up, gravity_sign, z, "
                    "refresh_orientation"
                ),
            )
            if rejection is not None:
                raise ScriptRejected(rejection)

            environment = dict(os.environ)
            environment.pop("OPENDESIGN_MCP_CONTROL_TOKEN", None)
            process_result = self.launcher.run(
                WorkerRequest(code=code),
                deadline_monotonic=started + self.timeout_seconds,
                environment=environment,
            )
            result = self._decode(process_result, started)
            completed = True
            return result
        except WorkerTerminationFailed:
            self.gate.mark_faulted()
            raise
        finally:
            if completed or self.gate.status != "faulted":
                self.gate.mark_completed()

    @staticmethod
    def _decode(
        process_result: WorkerProcessResult,
        started: float,
    ) -> ScriptExecutionResult:
        if process_result.returncode != 0:
            raise WorkerProtocolError(WorkerProtocolError.client_message)
        if process_result.stdout_truncated or not process_result.stdout.strip():
            raise WorkerProtocolError(WorkerProtocolError.client_message)

        try:
            raw = json.loads(process_result.stdout.decode("utf-8"))
            if not isinstance(raw, dict):
                raise TypeError("worker response must be an object")
            if raw.get("status") == "error":
                payload = WorkerErrorPayload.model_validate(raw)
                error_type = ERROR_TYPES[payload.code]
                message = (
                    payload.message
                    if payload.code == "UserScriptError"
                    else error_type.client_message
                )
                raise error_type(message)
            payload = WorkerSuccessPayload.model_validate(raw)
        except RfemMcpError:
            raise
        except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValidationError) as exc:
            raise WorkerProtocolError(WorkerProtocolError.client_message) from exc

        if len(payload.stdout.encode("utf-8")) > SCRIPT_STDOUT_LIMIT:
            raise WorkerProtocolError(WorkerProtocolError.client_message)
        return ScriptExecutionResult(
            stdout=payload.stdout,
            stdoutTruncated=payload.stdout_truncated,
            durationMs=max(0, round((time.monotonic() - started) * 1000)),
            orientation=payload.orientation,
            warnings=payload.warnings,
        )
