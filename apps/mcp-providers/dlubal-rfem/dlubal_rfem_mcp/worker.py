"""One-shot, private worker for RFEM script execution.

This module is invoked by :class:`ProductionWorkerLauncher`, not exposed as an
MCP server.  It accepts one JSON request on stdin and emits one JSON response
on stdout so untrusted script output cannot corrupt the parent protocol.
"""

from __future__ import annotations

import io
import math
import os
import sys
from contextlib import redirect_stdout
from typing import Any

from .sandbox import SAFE_BUILTINS, validate_code_ast
from .script_runner import (
    SCRIPT_STDOUT_LIMIT,
    WorkerErrorPayload,
    WorkerRequest,
    WorkerSuccessPayload,
)
from .session import RfemSession
from .settings import Settings


class BoundedTextBuffer(io.TextIOBase):
    """Capture text while retaining no more than a fixed UTF-8 byte budget."""

    def __init__(self, limit: int) -> None:
        self.limit = limit
        self._bytes = bytearray()
        self.truncated = False

    def writable(self) -> bool:
        return True

    def write(self, value: str) -> int:
        encoded = value.encode("utf-8")
        remaining = self.limit - len(self._bytes)
        if remaining > 0:
            self._bytes.extend(encoded[:remaining])
        if len(encoded) > remaining:
            self.truncated = True
        return len(value)

    def getvalue(self) -> str:
        return bytes(self._bytes).decode("utf-8", errors="ignore")


def _read_orientation(app: Any, rfem_module: Any) -> tuple[bool, str]:
    base_data = app.get_base_data()
    current = base_data.general_settings.global_axes_orientation
    z_up_value = rfem_module.BaseData.GeneralSettings.GLOBAL_AXES_ORIENTATION_ZUP
    z_up = current == z_up_value
    return z_up, "zUp" if z_up else "zDown"


def _install_orientation_helpers(
    scope: dict[str, Any],
    app: Any,
    rfem_module: Any,
) -> dict[str, str]:
    state = {"orientation": "zDown"}

    def apply(*, refreshed: bool) -> None:
        z_up, orientation = _read_orientation(app, rfem_module)
        state["orientation"] = orientation
        scope["z_up"] = z_up
        scope["gravity_sign"] = -1 if z_up else 1
        scope["z"] = (lambda height: height) if z_up else (lambda height: -height)
        if refreshed:
            print("[Orientation refreshed: Z-" + ("UP" if z_up else "DOWN") + "]")
        else:
            print(
                "[Z-axis: "
                + ("UP" if z_up else "DOWN")
                + ", gravity_sign="
                + str(scope["gravity_sign"])
                + "]"
            )

    def refresh_orientation() -> None:
        apply(refreshed=True)

    scope["refresh_orientation"] = refresh_orientation
    apply(refreshed=False)
    return state


def sanitize_user_error(exc: Exception, sensitive_values: tuple[str, ...]) -> str:
    """Return a bounded script error after redacting provider-local values."""
    message = f"{type(exc).__name__}: {exc}"
    for value in sensitive_values:
        if value:
            message = message.replace(value, "[REDACTED]")
    return message[:2048]


def execute_request(
    request: WorkerRequest,
    *,
    session: Any,
    rfem_module: Any,
    common_module: Any,
    sensitive_values: tuple[str, ...] = (),
) -> WorkerSuccessPayload | WorkerErrorPayload:
    """Execute a request against one fresh RFEM session in this worker process."""
    rejection = validate_code_ast(
        request.code,
        available_objects=(
            "app, rfem, common, math, z_up, gravity_sign, z, refresh_orientation"
        ),
    )
    if rejection is not None:
        return WorkerErrorPayload(
            status="error",
            code="UserScriptError",
            message=rejection[:2048],
        )

    capture = BoundedTextBuffer(SCRIPT_STDOUT_LIMIT)
    cleanup_warnings: list[str] = []
    try:
        with session.connection(cleanup_warnings=cleanup_warnings) as app:
            scope: dict[str, Any] = {
                "__builtins__": SAFE_BUILTINS.copy(),
                "app": app,
                "rfem": rfem_module,
                "common": common_module,
                "math": math,
            }
            with redirect_stdout(capture):
                try:
                    orientation_state = _install_orientation_helpers(
                        scope,
                        app,
                        rfem_module,
                    )
                except Exception:
                    return WorkerErrorPayload(
                        status="error",
                        code="OrientationUnavailable",
                        message="Unable to determine RFEM global axes.",
                    )
                try:
                    exec(compile(request.code, "<rfem-script>", "exec"), scope, scope)
                except Exception as exc:
                    return WorkerErrorPayload(
                        status="error",
                        code="UserScriptError",
                        message=sanitize_user_error(exc, sensitive_values),
                    )
    except Exception:
        return WorkerErrorPayload(
            status="error",
            code="RfemUnavailable",
            message="RFEM connection is unavailable.",
        )

    return WorkerSuccessPayload(
        status="completed",
        stdout=capture.getvalue(),
        stdoutTruncated=capture.truncated,
        orientation=orientation_state["orientation"],
        warnings=cleanup_warnings,
    )


def run_from_installed_rfem(
    request: WorkerRequest,
) -> WorkerSuccessPayload | WorkerErrorPayload:
    """Build the official Dlubal API objects only inside the worker process."""
    try:
        settings = Settings.load()
        from dlubal.api import common, rfem

        session = RfemSession(
            settings.api_key_name,
            settings.required_api_key,
            settings.api_url,
            settings.api_port,
        )
    except Exception:
        return WorkerErrorPayload(
            status="error",
            code="RfemUnavailable",
            message="RFEM connection is unavailable.",
        )

    env_file = os.environ.get("OPENDESIGN_ENV_FILE", "")
    return execute_request(
        request,
        session=session,
        rfem_module=rfem,
        common_module=common,
        sensitive_values=(
            settings.required_api_key,
            env_file,
            sys.executable,
            "python -m dlubal_rfem_mcp.worker",
        ),
    )


def main() -> int:
    """Read one request and emit its one protocol response."""
    os.environ.pop("OPENDESIGN_MCP_CONTROL_TOKEN", None)
    try:
        request = WorkerRequest.model_validate_json(sys.stdin.read())
        response = run_from_installed_rfem(request)
    except Exception as exc:
        sys.stderr.write(f"worker protocol failure: {type(exc).__name__}\n")
        return 2
    sys.stdout.write(response.model_dump_json(by_alias=True))
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
