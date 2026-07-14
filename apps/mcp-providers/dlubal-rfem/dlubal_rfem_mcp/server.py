from __future__ import annotations

from collections.abc import Callable
from json import JSONDecodeError
import os
import secrets
import threading
from typing import Any

from fastmcp import FastMCP
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictStr, ValidationError, model_validator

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


class VisibilityUpdate(BaseModel):
    """The narrow JSON contract for Desktop Host visibility changes."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    tool_name: StrictStr | None = Field(default=None, alias="toolName")
    key: StrictStr | None = None
    enabled: StrictBool

    @model_validator(mode="after")
    def exactly_one_identifier(self) -> "VisibilityUpdate":
        values = [value for value in (self.tool_name, self.key) if value is not None]
        if len(values) != 1 or not values[0].strip():
            raise ValueError("exactly one non-empty toolName or key is required")
        return self

    @property
    def selected_name(self) -> str:
        return tool_name_from_key(self.tool_name or self.key or "")


def authorize_visibility_request(request: Any):
    """Return a response when the desktop-only bearer token is absent or invalid."""
    from starlette.responses import JSONResponse

    token = os.environ.get("OPENDESIGN_MCP_CONTROL_TOKEN")
    if not token:
        return JSONResponse({"error": "visibility control unavailable"}, status_code=503)
    supplied = request.headers.get("authorization", "")
    expected = f"Bearer {token}"
    if not secrets.compare_digest(supplied, expected):
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    return None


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

        unauthorized = authorize_visibility_request(request)
        if unauthorized is not None:
            return unauthorized

        if request.method == "GET":
            return JSONResponse(await app_visibility_snapshot(app))

        try:
            update = VisibilityUpdate.model_validate(await request.json())
        except (JSONDecodeError, TypeError, ValidationError, ValueError):
            return JSONResponse(
                {"ok": False, "error": "invalid visibility update"},
                status_code=400,
            )
        name = update.selected_name
        if name not in TOOL_NAMES:
            return JSONResponse(
                {
                    "ok": False,
                    "error": "unknown RFEM MCP tool",
                },
                status_code=400,
            )

        if update.enabled:
            app.enable(names={name}, components={"tool"})
        else:
            app.disable(names={name}, components={"tool"})
        return JSONResponse(
            {
                "ok": True,
                "toolName": name,
                "enabled": update.enabled,
                "snapshot": await app_visibility_snapshot(app),
            }
        )

    return app


mcp = create_app()
