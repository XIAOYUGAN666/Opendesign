from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastmcp import FastMCP
from mcp.types import ToolAnnotations

from . import PROVIDER_ID, SERVER_VERSION
from .config import Settings
from .history import ToolHistoryStore
from .lifecycle import health_check, start_rfem
from .object_service import RfemObjectService
from .schema_catalog import SchemaCatalog
from .script_runner import run_script
from .session import RfemSession


TOOL_NAMES = (
    "dlubal_rfem_start_rfem",
    "dlubal_rfem_health_check",
    "dlubal_rfem_get_active_model_info",
    "dlubal_rfem_run_calculation",
    "dlubal_rfem_run_rfem_script",
    "dlubal_rfem_close_all_models",
    "dlubal_rfem_create_model",
    "dlubal_rfem_get_object_list",
    "dlubal_rfem_get_object_id_list",
    "dlubal_rfem_get_object",
    "dlubal_rfem_update_object_list",
    "dlubal_rfem_update_object",
    "dlubal_rfem_delete_object_list",
    "dlubal_rfem_delete_object",
    "dlubal_rfem_create_object_list",
    "dlubal_rfem_create_object",
    "dlubal_rfem_list_dlubal_api_files",
    "dlubal_rfem_get_pydantic_schema",
)


def read_annotations(title: str) -> ToolAnnotations:
    return ToolAnnotations(title=title, readOnlyHint=True, openWorldHint=True)


def write_annotations(title: str) -> ToolAnnotations:
    return ToolAnnotations(
        title=title,
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=False,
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


TOOL_METADATA = {
    "dlubal_rfem_start_rfem": (
        write_annotations("Start RFEM"),
        {"rfem", "external_effect"},
    ),
    "dlubal_rfem_health_check": (
        read_annotations("Read RFEM health"),
        {"rfem", "read", "health"},
    ),
    "dlubal_rfem_get_active_model_info": (
        read_annotations("Read active RFEM model"),
        {"rfem", "read"},
    ),
    "dlubal_rfem_run_calculation": (
        write_annotations("Run RFEM calculation"),
        {"rfem", "execute", "calculation"},
    ),
    "dlubal_rfem_run_rfem_script": (
        destructive_annotations("Run RFEM script"),
        {"rfem", "execute", "script", "destructive"},
    ),
    "dlubal_rfem_close_all_models": (
        destructive_annotations("Close all RFEM models"),
        {"rfem", "destructive"},
    ),
    "dlubal_rfem_create_model": (
        write_annotations("Create RFEM model"),
        {"rfem", "write", "create"},
    ),
    "dlubal_rfem_get_object_list": (
        read_annotations("Read RFEM objects"),
        {"rfem", "read"},
    ),
    "dlubal_rfem_get_object_id_list": (
        read_annotations("Read RFEM object ids"),
        {"rfem", "read"},
    ),
    "dlubal_rfem_get_object": (
        read_annotations("Read RFEM object"),
        {"rfem", "read"},
    ),
    "dlubal_rfem_update_object_list": (
        write_annotations("Update RFEM objects"),
        {"rfem", "write", "update"},
    ),
    "dlubal_rfem_update_object": (
        write_annotations("Update RFEM object"),
        {"rfem", "write", "update"},
    ),
    "dlubal_rfem_delete_object_list": (
        destructive_annotations("Delete RFEM objects"),
        {"rfem", "destructive", "delete"},
    ),
    "dlubal_rfem_delete_object": (
        destructive_annotations("Delete RFEM object"),
        {"rfem", "destructive", "delete"},
    ),
    "dlubal_rfem_create_object_list": (
        write_annotations("Create RFEM objects"),
        {"rfem", "write", "create"},
    ),
    "dlubal_rfem_create_object": (
        write_annotations("Create RFEM object"),
        {"rfem", "write", "create"},
    ),
    "dlubal_rfem_list_dlubal_api_files": (
        read_annotations("List Dlubal API schema files"),
        {"rfem", "read", "schema"},
    ),
    "dlubal_rfem_get_pydantic_schema": (
        read_annotations("Read Dlubal Pydantic schema"),
        {"rfem", "read", "schema"},
    ),
}


def tool_key(tool_name_or_key: str) -> str:
    value = tool_name_or_key.strip()
    return value if value.startswith("tool:") else f"tool:{value}"


def tool_name_from_key(tool_name_or_key: str) -> str:
    return tool_key(tool_name_or_key).removeprefix("tool:")


async def app_visibility_snapshot(app: FastMCP) -> dict[str, Any]:
    tools = await app.list_tools()
    return {
        "serverId": PROVIDER_ID,
        "tools": [
            {
                "key": tool_key(tool.name),
                "name": tool.name,
                "title": getattr(tool.annotations, "title", None)
                if tool.annotations is not None
                else tool.name,
                "description": tool.description,
                "tags": sorted(tool.tags),
                "annotations": tool.annotations.model_dump()
                if tool.annotations is not None
                else {},
            }
            for tool in tools
        ],
    }


def create_app(
    settings: Settings | None = None,
    *,
    session: RfemSession | None = None,
    history: ToolHistoryStore | None = None,
    catalog: SchemaCatalog | None = None,
    objects: RfemObjectService | None = None,
    script_executor: Callable[..., str] = run_script,
    start_executor: Callable[..., dict[str, Any]] = start_rfem,
    rfem_module: Any | None = None,
) -> FastMCP:
    runtime_cache: tuple[
        Settings,
        RfemSession,
        ToolHistoryStore,
        SchemaCatalog,
        RfemObjectService,
    ] | None = None

    def runtime() -> tuple[
        Settings,
        RfemSession,
        ToolHistoryStore,
        SchemaCatalog,
        RfemObjectService,
    ]:
        nonlocal runtime_cache
        if runtime_cache is None:
            active_settings = settings or Settings.load()
            active_session = session or RfemSession(
                active_settings.api_key_name,
                active_settings.api_key.get_secret_value(),
                active_settings.api_url,
            )
            active_history = history or ToolHistoryStore(
                active_settings.history_path, active_settings.history_limit
            )
            active_catalog = catalog or SchemaCatalog()
            active_objects = objects or RfemObjectService(
                active_session, active_catalog
            )
            runtime_cache = (
                active_settings,
                active_session,
                active_history,
                active_catalog,
                active_objects,
            )
        return runtime_cache

    app = FastMCP(PROVIDER_ID)

    @app.tool(
        name="dlubal_rfem_start_rfem",
        description="Start RFEM 6 and wait for its local API.",
        annotations=TOOL_METADATA["dlubal_rfem_start_rfem"][0],
        tags=TOOL_METADATA["dlubal_rfem_start_rfem"][1],
    )
    def tool_start_rfem() -> dict[str, Any]:
        active_settings, active_session, active_history, _, _ = runtime()
        with active_history.track(PROVIDER_ID, "dlubal_rfem_start_rfem", "external_effect"):
            return start_executor(active_settings, active_session)

    @app.tool(
        name="dlubal_rfem_health_check",
        description="Read MCP server and RFEM connection health.",
        annotations=TOOL_METADATA["dlubal_rfem_health_check"][0],
        tags=TOOL_METADATA["dlubal_rfem_health_check"][1],
    )
    def tool_health_check() -> dict[str, Any]:
        _, active_session, active_history, _, _ = runtime()
        with active_history.track(PROVIDER_ID, "dlubal_rfem_health_check", "read"):
            return health_check(
                active_session,
                server_version=SERVER_VERSION,
                available_tools=TOOL_NAMES,
            )

    @app.tool(
        name="dlubal_rfem_get_active_model_info",
        description="Read active RFEM model metadata.",
        annotations=TOOL_METADATA["dlubal_rfem_get_active_model_info"][0],
        tags=TOOL_METADATA["dlubal_rfem_get_active_model_info"][1],
    )
    def tool_get_active_model_info() -> dict[str, Any]:
        _, _, active_history, _, active_objects = runtime()
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_get_active_model_info", "read"
        ):
            return active_objects.get_active_model_info()

    @app.tool(
        name="dlubal_rfem_run_calculation",
        description="Run calculation on the active RFEM model.",
        annotations=TOOL_METADATA["dlubal_rfem_run_calculation"][0],
        tags=TOOL_METADATA["dlubal_rfem_run_calculation"][1],
    )
    def tool_run_calculation() -> dict[str, Any]:
        _, _, active_history, _, active_objects = runtime()
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_run_calculation", "execute"
        ):
            return active_objects.run_calculation()

    @app.tool(
        name="dlubal_rfem_run_rfem_script",
        description="Execute validated Python with app, rfem, and math.",
        annotations=TOOL_METADATA["dlubal_rfem_run_rfem_script"][0],
        tags=TOOL_METADATA["dlubal_rfem_run_rfem_script"][1],
    )
    def tool_run_rfem_script(code: str) -> str:
        _, active_session, active_history, _, _ = runtime()
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_run_rfem_script", "execute"
        ):
            module = rfem_module
            if module is None:
                from dlubal.api import rfem as module
            return script_executor(
                code,
                app=active_session.get_active_app(),
                rfem_module=module,
            )

    @app.tool(
        name="dlubal_rfem_close_all_models",
        description="Close all open RFEM models without saving changes.",
        annotations=TOOL_METADATA["dlubal_rfem_close_all_models"][0],
        tags=TOOL_METADATA["dlubal_rfem_close_all_models"][1],
    )
    def tool_close_all_models() -> dict[str, Any]:
        _, _, active_history, _, active_objects = runtime()
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_close_all_models", "destructive"
        ):
            return active_objects.close_all_models()

    @app.tool(
        name="dlubal_rfem_create_model",
        description="Create a new RFEM model.",
        annotations=TOOL_METADATA["dlubal_rfem_create_model"][0],
        tags=TOOL_METADATA["dlubal_rfem_create_model"][1],
    )
    def tool_create_model(model_name: str) -> dict[str, Any]:
        _, _, active_history, _, active_objects = runtime()
        with active_history.track(PROVIDER_ID, "dlubal_rfem_create_model", "write"):
            return active_objects.create_model(model_name)

    @app.tool(
        name="dlubal_rfem_get_object_list",
        description="Read multiple RFEM objects.",
        annotations=TOOL_METADATA["dlubal_rfem_get_object_list"][0],
        tags=TOOL_METADATA["dlubal_rfem_get_object_list"][1],
    )
    def tool_get_object_list(
        object_identifiers: list[dict[str, Any]],
    ) -> list[Any]:
        _, _, active_history, _, active_objects = runtime()
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_get_object_list", "read"
        ):
            return active_objects.get_object_list(object_identifiers)

    @app.tool(
        name="dlubal_rfem_get_object_id_list",
        description="Read RFEM object identifiers by type.",
        annotations=TOOL_METADATA["dlubal_rfem_get_object_id_list"][0],
        tags=TOOL_METADATA["dlubal_rfem_get_object_id_list"][1],
    )
    def tool_get_object_id_list(object_type_enum: int) -> Any:
        _, _, active_history, _, active_objects = runtime()
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_get_object_id_list", "read"
        ):
            return active_objects.get_object_id_list(object_type_enum)

    @app.tool(
        name="dlubal_rfem_get_object",
        description="Read one RFEM object.",
        annotations=TOOL_METADATA["dlubal_rfem_get_object"][0],
        tags=TOOL_METADATA["dlubal_rfem_get_object"][1],
    )
    def tool_get_object(no: int, pathname: str) -> Any:
        _, _, active_history, _, active_objects = runtime()
        with active_history.track(PROVIDER_ID, "dlubal_rfem_get_object", "read"):
            return active_objects.get_object(no, pathname)

    @app.tool(
        name="dlubal_rfem_update_object_list",
        description="Update multiple RFEM objects from validated schemas.",
        annotations=TOOL_METADATA["dlubal_rfem_update_object_list"][0],
        tags=TOOL_METADATA["dlubal_rfem_update_object_list"][1],
    )
    def tool_update_object_list(
        object_data_list: list[dict[str, Any]],
    ) -> dict[str, Any]:
        _, _, active_history, _, active_objects = runtime()
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_update_object_list", "write"
        ):
            return active_objects.update_object_list(object_data_list)

    @app.tool(
        name="dlubal_rfem_update_object",
        description="Update one RFEM object from a validated schema.",
        annotations=TOOL_METADATA["dlubal_rfem_update_object"][0],
        tags=TOOL_METADATA["dlubal_rfem_update_object"][1],
    )
    def tool_update_object(request: dict[str, Any], pathname: str) -> dict[str, Any]:
        _, _, active_history, _, active_objects = runtime()
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_update_object", "write"
        ):
            return active_objects.update_object(request, pathname)

    @app.tool(
        name="dlubal_rfem_delete_object_list",
        description="Delete multiple RFEM objects.",
        annotations=TOOL_METADATA["dlubal_rfem_delete_object_list"][0],
        tags=TOOL_METADATA["dlubal_rfem_delete_object_list"][1],
    )
    def tool_delete_object_list(
        object_data_list: list[dict[str, Any]],
    ) -> dict[str, Any]:
        _, _, active_history, _, active_objects = runtime()
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_delete_object_list", "destructive"
        ):
            return active_objects.delete_object_list(object_data_list)

    @app.tool(
        name="dlubal_rfem_delete_object",
        description="Delete one RFEM object.",
        annotations=TOOL_METADATA["dlubal_rfem_delete_object"][0],
        tags=TOOL_METADATA["dlubal_rfem_delete_object"][1],
    )
    def tool_delete_object(request: dict[str, Any], pathname: str) -> dict[str, Any]:
        _, _, active_history, _, active_objects = runtime()
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_delete_object", "destructive"
        ):
            return active_objects.delete_object(request, pathname)

    @app.tool(
        name="dlubal_rfem_create_object_list",
        description="Create multiple RFEM objects from validated schemas.",
        annotations=TOOL_METADATA["dlubal_rfem_create_object_list"][0],
        tags=TOOL_METADATA["dlubal_rfem_create_object_list"][1],
    )
    def tool_create_object_list(
        object_data_list: list[dict[str, Any]],
    ) -> dict[str, Any]:
        _, _, active_history, _, active_objects = runtime()
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_create_object_list", "write"
        ):
            return active_objects.create_object_list(object_data_list)

    @app.tool(
        name="dlubal_rfem_create_object",
        description="Create one RFEM object from a validated schema.",
        annotations=TOOL_METADATA["dlubal_rfem_create_object"][0],
        tags=TOOL_METADATA["dlubal_rfem_create_object"][1],
    )
    def tool_create_object(request: dict[str, Any], pathname: str) -> dict[str, Any]:
        _, _, active_history, _, active_objects = runtime()
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_create_object", "write"
        ):
            return active_objects.create_object(request, pathname)

    @app.tool(
        name="dlubal_rfem_list_dlubal_api_files",
        description="List available Dlubal Pydantic schema modules.",
        annotations=TOOL_METADATA["dlubal_rfem_list_dlubal_api_files"][0],
        tags=TOOL_METADATA["dlubal_rfem_list_dlubal_api_files"][1],
    )
    def tool_list_dlubal_api_files() -> list[str]:
        _, _, active_history, active_catalog, _ = runtime()
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_list_dlubal_api_files", "read"
        ):
            return active_catalog.list_api_files()

    @app.tool(
        name="dlubal_rfem_get_pydantic_schema",
        description="Read Pydantic JSON schemas for Dlubal object types.",
        annotations=TOOL_METADATA["dlubal_rfem_get_pydantic_schema"][0],
        tags=TOOL_METADATA["dlubal_rfem_get_pydantic_schema"][1],
    )
    def tool_get_pydantic_schema(
        path_list: list[str],
    ) -> dict[str, Any] | list[dict[str, Any]]:
        _, _, active_history, active_catalog, _ = runtime()
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_get_pydantic_schema", "read"
        ):
            schemas = [active_catalog.load_schema(path) for path in path_list]
            return schemas[0] if len(schemas) == 1 else schemas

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
