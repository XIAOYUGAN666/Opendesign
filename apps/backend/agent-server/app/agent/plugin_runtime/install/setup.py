"""Versioned setup protocol and durable operation identity."""

import json
import os
import subprocess
from queue import Empty, Queue
from dataclasses import dataclass
from collections.abc import Callable
from pathlib import Path
from threading import Event, RLock, Thread
from time import monotonic
from uuid import uuid4

from typing import Literal

from pydantic import BaseModel, ConfigDict

from ..configuration.package_settings import CONFIGURATION_ENV
from ..configuration.store import atomic_write
from ..package.manifest import package_path
from ..package.trust import digest, read_json

MAX_MESSAGE_BYTES = 64 * 1024
_OPERATIONS_LOCK = RLock()


class SetupCancelled(Exception):
    """The user stopped the current setup process."""


_SETUP_ENVIRONMENT = frozenset({
    "APPDATA", "COMMONPROGRAMFILES", "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES",
    "PROGRAMFILES(X86)", "SYSTEMDRIVE", "SYSTEMROOT", "TEMP", "TMP", "USERPROFILE", "WINDIR",
})


def _windows_child_path(path: Path) -> str:
    value = str(path)
    if os.name != "nt":
        return value
    if value.startswith("\\\\?\\UNC\\"):
        return "\\\\" + value[8:]
    return value.removeprefix("\\\\?\\")


class SetupRequestWire(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    protocolVersion: Literal[1] = 1
    operationId: str
    executionId: str
    packageVersion: str
    stepId: str
    reconcile: bool = False
    selectionRequestId: str | None = None
    optionId: str | None = None
    settingsAction: str | None = None
    arguments: dict[str, str | bool | int] | None = None


def run_setup_step(
    request: "SetupRequest",
    *,
    entry: str,
    entry_digest: str,
    cwd: Path,
    timeout: float,
    args: tuple[str, ...] = (),
    secret: bytes | None = None,
    configuration: str | None = None,
    data_directory: Path | None = None,
    administrator: bool = False,
    on_progress: Callable[[dict], None] | None = None,
    cancel: Event | None = None,
) -> dict:
    if cancel is not None and cancel.is_set():
        raise SetupCancelled()
    root = cwd.resolve(strict=True)
    executable = root.joinpath(*package_path(entry)).resolve(strict=True)
    if not executable.is_relative_to(root) or digest(executable.read_bytes()) != entry_digest:
        raise ValueError("invalidSetupEntrypoint")
    payload = (json.dumps(request.payload(), ensure_ascii=False) + "\n").encode("utf-8")
    if len(payload) > MAX_MESSAGE_BYTES:
        raise ValueError("invalidSetupMessage")
    env = {key: value for key, value in os.environ.items() if key.upper() in _SETUP_ENVIRONMENT}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if configuration is not None:
        env[CONFIGURATION_ENV] = configuration
    if data_directory is not None:
        data_directory.mkdir(parents=True, exist_ok=True)
        env["PLUGIN_DATA"] = _windows_child_path(data_directory.resolve(strict=True))
    if administrator:
        if secret is not None:
            raise ValueError("invalidAdministratorSetup")
        from .windows_process import run_elevated

        output, exit_code = run_elevated(executable, root, payload, timeout, args, data_directory, cancel)
        return parse_setup_result(request, output, exit_code, on_progress)
    try:
        if secret is None:
            child = subprocess.Popen(
                (_windows_child_path(executable), *args), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, cwd=_windows_child_path(root), env=env,
            )
            return _read_process(child, request, payload, timeout, on_progress, cancel)
        return _run_with_secret(request, executable, root, args, payload, secret, timeout, on_progress, env, cancel)
    except subprocess.TimeoutExpired as error:
        raise ValueError("setupTimeout") from error


def _run_with_secret(request, executable, root, args, payload, secret, timeout, on_progress, env, cancel):
    from .windows_process import secret_pipe

    with secret_pipe() as (handle, writer, startup):
        child = subprocess.Popen(
            (_windows_child_path(executable), *args, "--credential-handle", str(handle)),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            cwd=_windows_child_path(root), env=env, startupinfo=startup, close_fds=True,
        )
        delivery = os.dup(writer)

    def send_secret():
        try:
            with os.fdopen(delivery, "wb") as stream:
                stream.write(secret)
        except BrokenPipeError:
            pass

    sender = Thread(target=send_secret, daemon=True)
    sender.start()
    try:
        return _read_process(child, request, payload, timeout, on_progress, cancel)
    finally:
        sender.join(timeout=1)


def _read_process(child, request, payload, timeout, on_progress, cancel):
    events = Queue()
    deadline = monotonic() + timeout

    def exchange():
        try:
            child.stdin.write(payload)
            child.stdin.close()
            while line := child.stdout.readline(MAX_MESSAGE_BYTES + 2):
                events.put(line)
                if len(line.rstrip(b"\r\n")) > MAX_MESSAGE_BYTES:
                    break
        except OSError as error:
            events.put(error)
        finally:
            events.put(None)

    Thread(target=exchange, daemon=True).start()
    terminal = None
    try:
        while True:
            if cancel is not None and cancel.is_set():
                raise SetupCancelled()
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise ValueError("setupTimeout")
            try:
                event = events.get(timeout=min(remaining, 0.1))
            except Empty:
                continue
            if event is None:
                break
            if isinstance(event, OSError):
                raise ValueError("setupProcessFailed") from event
            if terminal is not None:
                raise ValueError("invalidSetupMessage")
            message = _parse_message(request, event.rstrip(b"\r\n"))
            if message["type"] != "progress":
                terminal = message
            elif on_progress is not None:
                on_progress(message)
        while child.poll() is None:
            if cancel is not None and cancel.is_set():
                raise SetupCancelled()
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise ValueError("setupTimeout")
            try:
                child.wait(timeout=min(remaining, 0.1))
            except subprocess.TimeoutExpired:
                continue
        if child.returncode != 0:
            raise ValueError("setupProcessFailed")
        if terminal is None:
            raise ValueError("missingSetupResult")
        return terminal
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()
        child.stdout.close()
        if not child.stdin.closed:
            child.stdin.close()


@dataclass(frozen=True, slots=True)
class SetupRequest:
    operation_id: str
    execution_id: str
    package_version: str
    step_id: str
    reconcile: bool = False
    selection_request_id: str | None = None
    option_id: str | None = None
    settings_action: str | None = None
    arguments: dict[str, str | bool | int] | None = None

    def payload(self) -> dict:
        return SetupRequestWire(
            operationId=self.operation_id, executionId=self.execution_id,
            packageVersion=self.package_version, stepId=self.step_id,
            reconcile=self.reconcile, selectionRequestId=self.selection_request_id,
            optionId=self.option_id,
            settingsAction=self.settings_action, arguments=self.arguments,
        ).model_dump(exclude_none=True)


def parse_setup_result(
    request: SetupRequest,
    output: bytes,
    exit_code: int,
    on_progress: Callable[[dict], None] | None = None,
) -> dict:
    if exit_code != 0:
        raise ValueError("setupProcessFailed")
    terminal = None
    for line in output.splitlines():
        if terminal is not None:
            raise ValueError("invalidSetupMessage")
        message = _parse_message(request, line)
        if message["type"] != "progress":
            terminal = message
        elif on_progress is not None:
            on_progress(message)
    if terminal is None:
        raise ValueError("missingSetupResult")
    return terminal


def _parse_message(request: SetupRequest, line: bytes) -> dict:
    if len(line) > MAX_MESSAGE_BYTES:
        raise ValueError("invalidSetupMessage")
    message = read_json(line)
    if type(message.get("protocolVersion")) is not int or any(
        message.get(key) != value for key, value in (
            ("protocolVersion", 1),
            ("operationId", request.operation_id),
            ("executionId", request.execution_id),
        )
    ):
        raise ValueError("staleSetupExecution")
    if message.get("type") not in ("progress", "selection", "completed", "failed"):
        raise ValueError("invalidSetupMessage")
    return message


class SetupOperation:
    def __init__(self, path: Path, state: dict):
        self.path = path
        self.state = state

    @classmethod
    def open(cls, path: Path, operation_id: str, package_version: str):
        try:
            state = read_json(path.read_bytes())
        except FileNotFoundError:
            state = {"operationId": operation_id, "packageVersion": package_version}
        if state["operationId"] != operation_id or state["packageVersion"] != package_version:
            raise ValueError("invalidSetupOperation")
        return cls(path, state)

    def _save(self, state: dict) -> None:
        atomic_write(self.path, json.dumps(state))
        self.state = state

    def begin(
        self, step_id: str, selection_request_id: str | None = None, option_id: str | None = None
    ) -> SetupRequest:
        with _OPERATIONS_LOCK:
            return self._begin(step_id, selection_request_id, option_id)

    def _begin(
        self, step_id: str, selection_request_id: str | None, option_id: str | None
    ) -> SetupRequest:
        try:
            state = read_json(self.path.read_bytes())
        except FileNotFoundError:
            state = self.state
        pending = state.get("result", {})
        saved_selection = state.get("selection", {}) if state.get("stepId") == step_id else {}
        if selection_request_id is None and option_id is None:
            selection_request_id = saved_selection.get("requestId")
            option_id = saved_selection.get("optionId")
        if pending.get("type") == "selection":
            choices = {item["id"] for item in pending["options"]}
            if selection_request_id != pending["selectionRequestId"] or option_id not in choices:
                raise ValueError("invalidSetupSelection")
        elif (selection_request_id is not None or option_id is not None) and (
            selection_request_id, option_id
        ) != (saved_selection.get("requestId"), saved_selection.get("optionId")):
            raise ValueError("invalidSetupSelection")
        interrupted = state.get("stepId") == step_id and (
            state.get("running", False) or pending.get("type") == "failed"
        )
        request = SetupRequest(
            state["operationId"], uuid4().hex, state["packageVersion"], step_id,
            interrupted, selection_request_id, option_id,
        )
        next_state = {**state, "stepId": step_id, "executionId": request.execution_id, "running": True}
        if selection_request_id is not None:
            next_state["selection"] = {"requestId": selection_request_id, "optionId": option_id}
        else:
            next_state.pop("selection", None)
        self._save(next_state)
        return request

    def finish(self, request: SetupRequest, result: dict) -> None:
        with _OPERATIONS_LOCK:
            self._finish(request, result)

    def _finish(self, request: SetupRequest, result: dict) -> None:
        current = read_json(self.path.read_bytes())
        if (
            current.get("executionId") != request.execution_id
            or current.get("operationId") != request.operation_id
            or current.get("packageVersion") != request.package_version
            or current.get("stepId") != request.step_id
            or not current.get("running")
        ):
            raise ValueError("staleSetupExecution")
        if result.get("type") not in ("selection", "completed", "failed"):
            raise ValueError("invalidSetupMessage")
        if result.get("type") == "selection":
            candidates = result.get("options")
            if not isinstance(result.get("selectionRequestId"), str) or not isinstance(candidates, list):
                raise ValueError("invalidSetupSelection")
            ids = [
                candidate.get("id") for candidate in candidates if isinstance(candidate, dict)
            ]
            if len(ids) != len(candidates) or not ids or any(
                not isinstance(item, str) or not item for item in ids
            ) or len(set(ids)) != len(ids):
                raise ValueError("invalidSetupSelection")
        next_state = {**current, "running": False, "result": result}
        if result["type"] != "failed":
            next_state.pop("selection", None)
        self._save(next_state)
