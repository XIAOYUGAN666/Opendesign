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


RFEM_SCRIPT_TOOL_DESCRIPTION = """Executes Python code against RFEM 6. Use this as the FIRST tool for any RFEM interaction — it connects internally and returns a clear error if RFEM is unreachable.

Available objects: 'app' (RFEM Application), 'rfem' (dlubal.api.rfem module), 'common' (dlubal.api.common module), 'math'.
No imports or 'with' blocks needed.

CRITICAL DATA TYPES (Protobuf gRPC):
- definition_nodes, nodes, members: ALWAYS int lists e.g. [1, 2] — NEVER strings!
- Enum fields: full label string e.g. "ANALYSIS_TYPE_GEOMETRICALLY_LINEAR", "TYPE_BEAM"
- load_direction: "LOAD_DIRECTION_GLOBAL_Z_OR_USER_DEFINED_W_TRUE_LENGTH"

Example — create a simply supported beam:
  app.delete_all_objects()
  app.create_object(rfem.structure_core.Material(no=1, name="S235"))
  app.create_object(rfem.structure_core.CrossSection(no=1, name="IPE 240", material=1))
  app.create_object(rfem.structure_core.Node(no=1, coordinate_1=0.0, coordinate_2=0.0, coordinate_3=0.0))
  app.create_object(rfem.structure_core.Node(no=2, coordinate_1=6.0, coordinate_2=0.0, coordinate_3=0.0))
  app.create_object(rfem.structure_core.Line(no=1, definition_nodes=[1, 2]))
  app.create_object(rfem.structure_core.Member(no=1, line=1, cross_section_start=1))
  app.create_object(rfem.types_for_nodes.NodalSupport(no=1, nodes=[1], spring_x=float('inf'), spring_y=float('inf'), spring_z=float('inf')))
  app.create_object(rfem.types_for_nodes.NodalSupport(no=2, nodes=[2], spring_y=float('inf'), spring_z=float('inf')))
  app.create_object(rfem.loading.StaticAnalysisSettings(no=1, analysis_type="ANALYSIS_TYPE_GEOMETRICALLY_LINEAR"))
  app.create_object(rfem.loading.LoadCase(no=1, name="LC1", static_analysis_settings=1, to_solve=True))
  app.create_object(rfem.loads.MemberLoad(no=1, load_type="LOAD_TYPE_FORCE", members=[1], load_case=1, load_distribution="LOAD_DISTRIBUTION_UNIFORM", load_direction="LOAD_DIRECTION_GLOBAL_Z_OR_USER_DEFINED_W_TRUE_LENGTH", magnitude=-10000))

Use inspect_rfem_api first to confirm exact installed classes, fields, enum values, relation fields, and app method signatures.
"""


RFEM_INSPECT_TOOL_DESCRIPTION = """Look up the EXACT RFEM API field names, types, enum values, AND app method signatures from the INSTALLED RFEM build — copy them verbatim into run_rfem_script. Deterministic and version-exact; works even when RFEM is NOT running (no connection needed).

Use this to find the precise identifier/signature to type.

Query forms:
- Object:            inspect_rfem_api("LoadCase")              -> fields with types, enums, relations
- Object (filtered): inspect_rfem_api("LoadCase weight")       -> only fields matching the term(s)
- Enum (filtered):   inspect_rfem_api("ActionCategory office") -> matching enum value names (never dumps all 400+)
- Method:            inspect_rfem_api("set_base_data")         -> the app.* method signature (e.g. keyword-only args)
- Keyword search:    inspect_rfem_api("concrete addon")        -> ranked matches across classes/fields/enums/methods

Examples that prevent common mistakes:
- inspect_rfem_api("concrete addon")  -> base_data.addons.concrete_design_active
- inspect_rfem_api("stress")          -> stress_strain_analysis_active  (NOT stress_analysis_active)
- inspect_rfem_api("set_base_data")   -> set_base_data(*, base_data=..., ...) — base_data is KEYWORD-only
- inspect_rfem_api("ActionCategory office") -> the exact enum value to assign to LoadCase.action_category
"""


_ORIENTATION_PREAMBLE = """\
try:
    _bd_orient = app.get_base_data()
    z_up = (_bd_orient.general_settings.global_axes_orientation ==
            rfem.BaseData.GeneralSettings.GLOBAL_AXES_ORIENTATION_ZUP)
except Exception:
    z_up = False
gravity_sign = -1 if z_up else 1
z = (lambda h: h) if z_up else (lambda h: -h)
print("[Z-axis: " + ("UP" if z_up else "DOWN") + ", gravity_sign=" + str(gravity_sign) + "]")

def refresh_orientation():
    global z_up, gravity_sign, z
    try:
        _bd2 = app.get_base_data()
        z_up = (_bd2.general_settings.global_axes_orientation ==
                rfem.BaseData.GeneralSettings.GLOBAL_AXES_ORIENTATION_ZUP)
    except Exception:
        z_up = False
    gravity_sign = -1 if z_up else 1
    z = (lambda h: h) if z_up else (lambda h: -h)
    print("[Orientation refreshed: Z-" + ("UP" if z_up else "DOWN") + "]")

"""


TOOL_DEFINITIONS = {
    "health_check": RfemToolDefinition(
        name="health_check",
        description="Read MCP server and RFEM connection health.",
        annotations=read_annotations("Read RFEM health"),
        tags={"rfem", "read", "health"},
    ),
    "run_rfem_script": RfemToolDefinition(
        name="run_rfem_script",
        description=RFEM_SCRIPT_TOOL_DESCRIPTION,
        annotations=destructive_annotations("Run RFEM script"),
        tags={"rfem", "execute", "script", "destructive"},
    ),
    "inspect_rfem_api": RfemToolDefinition(
        name="inspect_rfem_api",
        description=RFEM_INSPECT_TOOL_DESCRIPTION,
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
                        exec(_ORIENTATION_PREAMBLE + code, safe_globals, safe_globals)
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
