from __future__ import annotations

from collections.abc import Callable
import threading
from typing import Any

from fastmcp import FastMCP

from . import PROVIDER_ID, SERVER_VERSION
from .lifecycle import ProviderHealthProbe, build_health_probe
from .logging_config import ToolAuditMiddleware
from .script_runner import RfemScriptRunner
from .tools import (
    TOOL_DEFINITIONS,
    TOOL_NAMES,
    RuntimeBundle,
    default_api_inspector,
    register_tools,
)


def tool_key(tool_name_or_key: str) -> str:
    value = tool_name_or_key.strip()
    return value if value.startswith("tool:") else f"tool:{value}"


def tool_name_from_key(tool_name_or_key: str) -> str:
    return tool_key(tool_name_or_key).removeprefix("tool:")


async def app_visibility_snapshot(app: FastMCP) -> dict[str, Any]:
    visible_tools = {tool.name: tool for tool in await app.list_tools()}
    return {
        "serverId": PROVIDER_ID,
        "tools": [
            {
                "key": tool_key(name),
                "name": name,
                "title": getattr(definition.annotations, "title", None) or name,
                "description": definition.description,
                "tags": sorted(definition.tags),
                "annotations": definition.annotations.model_dump(),
                "enabled": name in visible_tools,
            }
            for name, definition in TOOL_DEFINITIONS.items()
        ],
    }


def make_lazy_runtime(factory: Callable[[], Any]) -> Callable[[], Any]:
    """Initialize a provider runtime once, retrying only failed initialization."""
    sentinel = object()
    runtime_cache: Any = sentinel
    lock = threading.Lock()

    def runtime() -> Any:
        nonlocal runtime_cache
        with lock:
            if runtime_cache is sentinel:
                runtime_cache = factory()
            return runtime_cache

    return runtime


def create_app(
    *,
    runner: RfemScriptRunner | None = None,
    health_probe: ProviderHealthProbe | None = None,
    api_inspector: Callable[[str], str] = default_api_inspector,
) -> FastMCP:
    def build_runtime() -> RuntimeBundle:
        active_runner = runner if runner is not None else RfemScriptRunner()
        active_health_probe = (
            health_probe
            if health_probe is not None
            else build_health_probe(active_runner.gate)
        )
        return RuntimeBundle(
            runner=active_runner,
            health_probe=active_health_probe,
        )

    runtime = make_lazy_runtime(build_runtime)

    app = FastMCP(
        PROVIDER_ID,
        version=SERVER_VERSION,
        mask_error_details=True,
        strict_input_validation=True,
        instructions=(
            "RFEM 6 MCP server. Use inspect_rfem_api when an API identifier or "
            "signature is uncertain, then use run_rfem_script for actual RFEM operations."
        ),
    )
    app.add_middleware(ToolAuditMiddleware(excluded_tools={"health_check"}))

    register_tools(
        app,
        runtime,
        api_inspector=api_inspector,
    )

    @app.custom_route("/opendesign/visibility/tools", methods=["GET", "POST"])
    async def visibility_tools_route(request):
        from starlette.responses import JSONResponse

        if request.method == "GET":
            return JSONResponse(await app_visibility_snapshot(app))

        payload = await request.json()
        tool_name = str(payload.get("toolName") or payload.get("key") or "")
        enabled = bool(payload.get("enabled"))
        key = tool_key(tool_name)
        name = tool_name_from_key(key)
        if name not in TOOL_NAMES:
            return JSONResponse(
                {
                    "ok": False,
                    "error": f"Unknown RFEM MCP tool: {tool_name}",
                    "snapshot": await app_visibility_snapshot(app),
                },
                status_code=400,
            )

        if enabled:
            app.enable(names={name}, components={"tool"})
        else:
            app.disable(names={name}, components={"tool"})
        return JSONResponse(
            {
                "ok": True,
                "toolName": name,
                "enabled": enabled,
                "snapshot": await app_visibility_snapshot(app),
            }
        )

    return app


mcp = create_app()
