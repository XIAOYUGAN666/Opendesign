"""FastMCP adapters for the three public RFEM tools."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.tools.tool import ToolResult
from mcp.types import ToolAnnotations
from pydantic import Field

from .lifecycle import ProviderHealthProbe
from .script_runner import RfemMcpError, RfemScriptRunner, ScriptExecutionResult


@dataclass(frozen=True)
class RfemToolDefinition:
    name: str
    description: str
    annotations: ToolAnnotations
    tags: set[str]


@dataclass(frozen=True)
class RuntimeBundle:
    """The provider-local dependencies shared by the public adapters."""

    runner: RfemScriptRunner
    health_probe: ProviderHealthProbe


RuntimeProvider = Callable[[], RuntimeBundle]


def read_annotations(title: str) -> ToolAnnotations:
    return ToolAnnotations(
        title=title,
        readOnlyHint=True,
        destructiveHint=False,
        openWorldHint=True,
    )


def destructive_annotations(title: str) -> ToolAnnotations:
    return ToolAnnotations(
        title=title,
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=False,
        openWorldHint=True,
    )


RFEM_SCRIPT_TOOL_DESCRIPTION = """Execute Python code against RFEM 6 for actual RFEM reads and writes. Use health_check when you only need provider or RFEM reachability. When an installed RFEM API identifier or signature is uncertain, use inspect_rfem_api before writing the script.

Before changing RFEM, query the current state. The script must verify its explicit target model/object and required preconditions, then abort when they do not match. This generic code tool does not independently enforce those target or precondition checks.

A timeout, connection loss, or error can leave RFEM external state unknown; query state before retrying and never blindly rerun the script. A successful script result alone does not verify the requested postcondition; query RFEM afterwards.

Available objects: 'app' (RFEM Application), 'rfem' (dlubal.api.rfem module), 'common' (dlubal.api.common module), 'math', plus z_up, gravity_sign, z(height), and refresh_orientation().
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

Use only installed classes, fields, enum values, relation fields, and app method signatures confirmed by inspect_rfem_api.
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


async def _visible_tool_names(app: FastMCP) -> list[str]:
    maybe_tools = app.list_tools()
    tools = await maybe_tools if inspect.isawaitable(maybe_tools) else maybe_tools
    return [tool.name for tool in tools]


def _render_script_output(result: ScriptExecutionResult) -> str:
    if not result.stdout.strip():
        return "Command executed. (No textual output)"
    label = "Output (truncated):" if result.stdout_truncated else "Output:"
    return f"{label}\n{result.stdout}"


def register_tools(
    app: FastMCP,
    runtime: RuntimeProvider,
    *,
    api_inspector: Callable[[str], str] = default_api_inspector,
) -> None:
    """Register the provider's fixed public tool surface."""
    health_tool = TOOL_DEFINITIONS["health_check"]

    @app.tool(
        name=health_tool.name,
        description=health_tool.description,
        annotations=health_tool.annotations,
        tags=health_tool.tags,
    )
    async def tool_health_check() -> dict[str, Any]:
        bundle = runtime()
        health = bundle.health_probe.snapshot(
            declared_tools=TOOL_NAMES,
            visible_tools=await _visible_tool_names(app),
        )
        return health.model_dump(by_alias=True)

    script_tool = TOOL_DEFINITIONS["run_rfem_script"]

    @app.tool(
        name=script_tool.name,
        description=script_tool.description,
        annotations=script_tool.annotations,
        tags=script_tool.tags,
        output_schema=ScriptExecutionResult.model_json_schema(by_alias=True),
    )
    def tool_run_rfem_script(
        code: Annotated[
            str,
            Field(
                description=(
                    "Python code to execute in a short-lived RFEM worker process."
                )
            ),
        ],
    ) -> ToolResult:
        try:
            result = runtime().runner.execute(code)
        except RfemMcpError as exc:
            raise ToolError(str(exc) or exc.client_message) from exc
        except Exception as exc:
            raise RuntimeError("RFEM script execution failed.") from exc

        return ToolResult(
            content=_render_script_output(result),
            structured_content=result.model_dump(by_alias=True),
        )

    inspect_tool = TOOL_DEFINITIONS["inspect_rfem_api"]

    @app.tool(
        name=inspect_tool.name,
        description=inspect_tool.description,
        annotations=inspect_tool.annotations,
        tags=inspect_tool.tags,
    )
    def tool_inspect_rfem_api(
        query: Annotated[
            str,
            Field(description="Installed RFEM API class, method, enum, or keyword query."),
        ],
    ) -> str:
        try:
            result = api_inspector(query)
        except Exception as exc:
            raise ToolError("RFEM API inspection failed.") from exc
        return result
