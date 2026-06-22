from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastmcp import FastMCP

from . import PROVIDER_ID, PROVIDER_NAME, SERVER_VERSION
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


def create_app(
    settings: Settings,
    *,
    session: RfemSession | None = None,
    history: ToolHistoryStore | None = None,
    catalog: SchemaCatalog | None = None,
    objects: RfemObjectService | None = None,
    script_executor: Callable[..., str] = run_script,
    start_executor: Callable[..., dict[str, Any]] = start_rfem,
    rfem_module: Any | None = None,
) -> FastMCP:
    active_session = session or RfemSession(
        settings.api_key_name,
        settings.api_key.get_secret_value(),
        settings.api_url,
    )
    active_history = history or ToolHistoryStore(
        settings.history_path, settings.history_limit
    )
    active_catalog = catalog or SchemaCatalog()
    active_objects = objects or RfemObjectService(active_session, active_catalog)
    mcp = FastMCP(PROVIDER_NAME)

    @mcp.tool(
        name="dlubal_rfem_start_rfem",
        description="Start RFEM 6 and wait for its local API.",
    )
    def tool_start_rfem() -> dict[str, Any]:
        with active_history.track(PROVIDER_ID, "dlubal_rfem_start_rfem", "external_effect"):
            return start_executor(settings, active_session)

    @mcp.tool(
        name="dlubal_rfem_health_check",
        description="Read MCP server and RFEM connection health.",
    )
    def tool_health_check() -> dict[str, Any]:
        with active_history.track(PROVIDER_ID, "dlubal_rfem_health_check", "read"):
            return health_check(
                active_session,
                server_version=SERVER_VERSION,
                available_tools=TOOL_NAMES,
            )

    @mcp.tool(
        name="dlubal_rfem_get_active_model_info",
        description="Read active RFEM model metadata.",
    )
    def tool_get_active_model_info() -> dict[str, Any]:
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_get_active_model_info", "read"
        ):
            return active_objects.get_active_model_info()

    @mcp.tool(
        name="dlubal_rfem_run_calculation",
        description="Run calculation on the active RFEM model.",
    )
    def tool_run_calculation() -> dict[str, Any]:
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_run_calculation", "execute"
        ):
            return active_objects.run_calculation()

    @mcp.tool(
        name="dlubal_rfem_run_rfem_script",
        description="Execute validated Python with app, rfem, and math.",
    )
    def tool_run_rfem_script(code: str) -> str:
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

    @mcp.tool(
        name="dlubal_rfem_close_all_models",
        description="Close all open RFEM models without saving changes.",
    )
    def tool_close_all_models() -> dict[str, Any]:
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_close_all_models", "destructive"
        ):
            return active_objects.close_all_models()

    @mcp.tool(name="dlubal_rfem_create_model", description="Create a new RFEM model.")
    def tool_create_model(model_name: str) -> dict[str, Any]:
        with active_history.track(PROVIDER_ID, "dlubal_rfem_create_model", "write"):
            return active_objects.create_model(model_name)

    @mcp.tool(
        name="dlubal_rfem_get_object_list",
        description="Read multiple RFEM objects.",
    )
    def tool_get_object_list(
        object_identifiers: list[dict[str, Any]],
    ) -> list[Any]:
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_get_object_list", "read"
        ):
            return active_objects.get_object_list(object_identifiers)

    @mcp.tool(
        name="dlubal_rfem_get_object_id_list",
        description="Read RFEM object identifiers by type.",
    )
    def tool_get_object_id_list(object_type_enum: int) -> Any:
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_get_object_id_list", "read"
        ):
            return active_objects.get_object_id_list(object_type_enum)

    @mcp.tool(name="dlubal_rfem_get_object", description="Read one RFEM object.")
    def tool_get_object(no: int, pathname: str) -> Any:
        with active_history.track(PROVIDER_ID, "dlubal_rfem_get_object", "read"):
            return active_objects.get_object(no, pathname)

    @mcp.tool(
        name="dlubal_rfem_update_object_list",
        description="Update multiple RFEM objects from validated schemas.",
    )
    def tool_update_object_list(
        object_data_list: list[dict[str, Any]],
    ) -> dict[str, Any]:
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_update_object_list", "write"
        ):
            return active_objects.update_object_list(object_data_list)

    @mcp.tool(
        name="dlubal_rfem_update_object",
        description="Update one RFEM object from a validated schema.",
    )
    def tool_update_object(request: dict[str, Any], pathname: str) -> dict[str, Any]:
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_update_object", "write"
        ):
            return active_objects.update_object(request, pathname)

    @mcp.tool(
        name="dlubal_rfem_delete_object_list",
        description="Delete multiple RFEM objects.",
    )
    def tool_delete_object_list(
        object_data_list: list[dict[str, Any]],
    ) -> dict[str, Any]:
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_delete_object_list", "destructive"
        ):
            return active_objects.delete_object_list(object_data_list)

    @mcp.tool(name="dlubal_rfem_delete_object", description="Delete one RFEM object.")
    def tool_delete_object(request: dict[str, Any], pathname: str) -> dict[str, Any]:
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_delete_object", "destructive"
        ):
            return active_objects.delete_object(request, pathname)

    @mcp.tool(
        name="dlubal_rfem_create_object_list",
        description="Create multiple RFEM objects from validated schemas.",
    )
    def tool_create_object_list(
        object_data_list: list[dict[str, Any]],
    ) -> dict[str, Any]:
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_create_object_list", "write"
        ):
            return active_objects.create_object_list(object_data_list)

    @mcp.tool(
        name="dlubal_rfem_create_object",
        description="Create one RFEM object from a validated schema.",
    )
    def tool_create_object(request: dict[str, Any], pathname: str) -> dict[str, Any]:
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_create_object", "write"
        ):
            return active_objects.create_object(request, pathname)

    @mcp.tool(
        name="dlubal_rfem_list_dlubal_api_files",
        description="List available Dlubal Pydantic schema modules.",
    )
    def tool_list_dlubal_api_files() -> list[str]:
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_list_dlubal_api_files", "read"
        ):
            return active_catalog.list_api_files()

    @mcp.tool(
        name="dlubal_rfem_get_pydantic_schema",
        description="Read Pydantic JSON schemas for Dlubal object types.",
    )
    def tool_get_pydantic_schema(
        path_list: list[str],
    ) -> dict[str, Any] | list[dict[str, Any]]:
        with active_history.track(
            PROVIDER_ID, "dlubal_rfem_get_pydantic_schema", "read"
        ):
            schemas = [active_catalog.load_schema(path) for path in path_list]
            return schemas[0] if len(schemas) == 1 else schemas

    return mcp
