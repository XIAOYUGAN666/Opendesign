from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastmcp import FastMCP

from . import PROVIDER_ID, SERVER_VERSION
from .session import RfemSession
from .settings import Settings
from .tools import TOOL_DEFINITIONS, TOOL_NAMES, default_api_inspector, register_tools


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


def create_app(
    settings: Settings | None = None,
    *,
    session: RfemSession | None = None,
    api_inspector: Callable[[str], str] = default_api_inspector,
    rfem_module: Any | None = None,
    common_module: Any | None = None,
) -> FastMCP:
    runtime_cache: tuple[Settings, RfemSession] | None = None

    def runtime() -> tuple[Settings, RfemSession]:
        nonlocal runtime_cache
        if runtime_cache is None:
            active_settings = settings or Settings.load()
            active_session = session or RfemSession(
                active_settings.api_key_name,
                active_settings.required_api_key,
                active_settings.api_url,
                active_settings.api_port,
            )
            runtime_cache = (active_settings, active_session)
        return runtime_cache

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

    register_tools(
        app,
        runtime,
        api_inspector=api_inspector,
        rfem_module=rfem_module,
        common_module=common_module,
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
