from __future__ import annotations

import io
import queue
import sys
import threading
import traceback
from collections.abc import Callable
from typing import Any

from fastmcp import FastMCP
from mcp.types import ToolAnnotations

from . import SERVER_VERSION
from .lifecycle import health_check
from .sandbox import SAFE_BUILTINS, validate_code_ast
from .session import RfemSession
from .settings import Settings


TOOL_NAMES = (
    "dlubal_rfem_health_check",
    "dlubal_rfem_run_rfem_script",
    "dlubal_rfem_inspect_rfem_api",
)


RuntimeProvider = Callable[[], tuple[Settings, RfemSession]]


def read_annotations(title: str) -> ToolAnnotations:
    return ToolAnnotations(title=title, readOnlyHint=True, openWorldHint=True)


def destructive_annotations(title: str) -> ToolAnnotations:
    return ToolAnnotations(
        title=title,
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=False,
        openWorldHint=True,
    )


TOOL_METADATA = {
    "dlubal_rfem_health_check": (
        read_annotations("Read RFEM health"),
        {"rfem", "read", "health"},
    ),
    "dlubal_rfem_run_rfem_script": (
        destructive_annotations("Run RFEM script"),
        {"rfem", "execute", "script", "destructive"},
    ),
    "dlubal_rfem_inspect_rfem_api": (
        read_annotations("Inspect RFEM API"),
        {"rfem", "read", "schema"},
    ),
}


def default_api_inspector(query: str) -> str:
    from .introspection import inspect_rfem_api

    return inspect_rfem_api(query)


def register_tools(
    app: FastMCP,
    runtime: RuntimeProvider,
    *,
    api_inspector: Callable[[str], str] = default_api_inspector,
    rfem_module: Any | None = None,
    common_module: Any | None = None,
) -> None:
    @app.tool(
        name="dlubal_rfem_health_check",
        description="Read MCP server and RFEM connection health.",
        annotations=TOOL_METADATA["dlubal_rfem_health_check"][0],
        tags=TOOL_METADATA["dlubal_rfem_health_check"][1],
    )
    def tool_health_check() -> dict[str, Any]:
        _, active_session = runtime()
        return health_check(
            active_session,
            server_version=SERVER_VERSION,
            available_tools=TOOL_NAMES,
        )

    @app.tool(
        name="dlubal_rfem_run_rfem_script",
        description=(
            "Execute Python against the running RFEM 6 API. "
            "Available objects are app, rfem, common, and math. Use "
            "dlubal_rfem_inspect_rfem_api first to confirm exact classes, "
            "field names, enum values, and app method signatures."
        ),
        annotations=TOOL_METADATA["dlubal_rfem_run_rfem_script"][0],
        tags=TOOL_METADATA["dlubal_rfem_run_rfem_script"][1],
    )
    def tool_run_rfem_script(code: str) -> str:
        _, active_session = runtime()
        module = rfem_module
        common = common_module
        if module is None:
            from dlubal.api import rfem as module
        if common is None:
            from dlubal.api import common as common

        error = validate_code_ast(
            code,
            available_objects="app, rfem, common, math",
        )
        if error:
            return error

        try:
            with active_session.connection() as active_app:
                safe_globals = {
                    "__builtins__": SAFE_BUILTINS.copy(),
                    "rfem": module,
                    "common": common,
                    "app": active_app,
                    "math": __import__("math"),
                }

                capture = io.StringIO()
                result_q: queue.Queue[str] = queue.Queue()

                def _run() -> None:
                    orig = sys.stdout
                    sys.stdout = capture
                    try:
                        exec(code, safe_globals, safe_globals)
                        result_q.put("Success")
                    except Exception:
                        result_q.put(f"RuntimeError: {traceback.format_exc()}")
                    finally:
                        sys.stdout = orig

                t = threading.Thread(target=_run, daemon=True)
                t.start()
                t.join(timeout=120)

                if t.is_alive():
                    return (
                        "TimeoutError: Script exceeded 120s. Calculation may "
                        "still be running in the background."
                    )

                status = result_q.get()
                output = capture.getvalue()

                if status == "Success":
                    return (
                        f"Output:\n{output}"
                        if output.strip()
                        else "Command executed. (No textual output)"
                    )

                return status
        except RuntimeError as exc:
            return f"CRITICAL: {exc}"
        except Exception as exc:
            return f"CRITICAL: Could not connect to RFEM. Is it running? Error: {exc}"

    @app.tool(
        name="dlubal_rfem_inspect_rfem_api",
        description=(
            "Look up exact RFEM API field names, enum values, object paths, "
            "and app method signatures from the installed dlubal.api package. "
            "This does not connect to RFEM."
        ),
        annotations=TOOL_METADATA["dlubal_rfem_inspect_rfem_api"][0],
        tags=TOOL_METADATA["dlubal_rfem_inspect_rfem_api"][1],
    )
    def tool_inspect_rfem_api(query: str) -> str:
        return api_inspector(query)
