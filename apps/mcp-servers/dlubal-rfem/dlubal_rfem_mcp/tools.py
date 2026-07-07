from __future__ import annotations

import io
import queue
import sys
import threading
import time
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from fastmcp import FastMCP
from mcp.types import ToolAnnotations

from . import SERVER_VERSION
from .lifecycle import health_check
from .logging_config import log_tool_call
from .sandbox import SAFE_BUILTINS, validate_code_ast
from .session import RfemSession
from .settings import Settings


RuntimeProvider = Callable[[], tuple[Settings, RfemSession]]


@dataclass(frozen=True)
class RfemToolDefinition:
    name: str
    description: str
    annotations: ToolAnnotations
    tags: set[str]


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


TOOL_DEFINITIONS = {
    "health_check": RfemToolDefinition(
        name="health_check",
        description="Read MCP server and RFEM connection health.",
        annotations=read_annotations("Read RFEM health"),
        tags={"rfem", "read", "health"},
    ),
    "run_rfem_script": RfemToolDefinition(
        name="run_rfem_script",
        description=(
            "Execute Python against the running RFEM 6 API. "
            "Available objects are app, rfem, common, and math. Use "
            "inspect_rfem_api first to confirm exact classes, "
            "field names, enum values, and app method signatures."
        ),
        annotations=destructive_annotations("Run RFEM script"),
        tags={"rfem", "execute", "script", "destructive"},
    ),
    "inspect_rfem_api": RfemToolDefinition(
        name="inspect_rfem_api",
        description=(
            "Look up exact RFEM API field names, enum values, object paths, "
            "and app method signatures from the installed dlubal.api package. "
            "This does not connect to RFEM."
        ),
        annotations=read_annotations("Inspect RFEM API"),
        tags={"rfem", "read", "schema"},
    ),
}

TOOL_NAMES = tuple(TOOL_DEFINITIONS)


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
    health_tool = TOOL_DEFINITIONS["health_check"]

    @app.tool(
        name=health_tool.name,
        description=health_tool.description,
        annotations=health_tool.annotations,
        tags=health_tool.tags,
    )
    def tool_health_check() -> dict[str, Any]:
        _, active_session = runtime()
        return health_check(
            active_session,
            server_version=SERVER_VERSION,
            available_tools=TOOL_NAMES,
        )

    script_tool = TOOL_DEFINITIONS["run_rfem_script"]

    @app.tool(
        name=script_tool.name,
        description=script_tool.description,
        annotations=script_tool.annotations,
        tags=script_tool.tags,
    )
    def tool_run_rfem_script(code: str) -> str:
        start = time.monotonic()

        try:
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
                log_tool_call(
                    "run_rfem_script",
                    (time.monotonic() - start) * 1000,
                    False,
                )
                return error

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

                duration_ms = (time.monotonic() - start) * 1000
                if t.is_alive():
                    log_tool_call("run_rfem_script", duration_ms, False)
                    return (
                        "TimeoutError: Script exceeded 120s. Calculation may "
                        "still be running in the background."
                    )

                status = result_q.get()
                output = capture.getvalue()

                if status == "Success":
                    log_tool_call("run_rfem_script", duration_ms, True)
                    return (
                        f"Output:\n{output}"
                        if output.strip()
                        else "Command executed. (No textual output)"
                    )

                log_tool_call("run_rfem_script", duration_ms, False)
                return status
        except RuntimeError as exc:
            log_tool_call(
                "run_rfem_script",
                (time.monotonic() - start) * 1000,
                False,
            )
            return f"CRITICAL: {exc}"
        except Exception as exc:
            log_tool_call(
                "run_rfem_script",
                (time.monotonic() - start) * 1000,
                False,
            )
            return f"CRITICAL: Could not connect to RFEM. Is it running? Error: {exc}"

    inspect_tool = TOOL_DEFINITIONS["inspect_rfem_api"]

    @app.tool(
        name=inspect_tool.name,
        description=inspect_tool.description,
        annotations=inspect_tool.annotations,
        tags=inspect_tool.tags,
    )
    def tool_inspect_rfem_api(query: str) -> str:
        start = time.monotonic()
        try:
            result = api_inspector(query)
            log_tool_call(
                "inspect_rfem_api",
                (time.monotonic() - start) * 1000,
                True,
            )
            return result
        except Exception as exc:
            log_tool_call(
                "inspect_rfem_api",
                (time.monotonic() - start) * 1000,
                False,
            )
            return f"inspect_rfem_api error: {exc}"
