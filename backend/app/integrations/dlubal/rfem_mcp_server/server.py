from __future__ import annotations

import json
import os
import subprocess
import time
from typing import Any

from app.integrations.dlubal.rfem_mcp_server.config import RFEMServerSettings
from app.integrations.dlubal.rfem_mcp_server.schema_tools import (
    get_msg_class,
    load_pydantic_schema,
    parse_dict_to_message,
    pull_dependencies,
)
from app.integrations.dlubal.rfem_mcp_server.schema_tools import (
    list_dlubal_api_files as list_api_files,
)
from app.integrations.dlubal.rfem_mcp_server.script_tools import execute_rfem_script
from app.integrations.dlubal.rfem_mcp_server.session import RFEMSession

READ_ANNOTATIONS = {"readOnlyHint": True, "destructiveHint": False}
WRITE_ANNOTATIONS = {"readOnlyHint": False, "destructiveHint": True}


def create_app(
    settings: RFEMServerSettings | None = None,
    *,
    application_cls: type | None = None,
):
    from fastmcp import FastMCP

    settings = settings or RFEMServerSettings().with_resolved_api_key()
    mcp = FastMCP("dlubal-rfem")
    session = RFEMSession(settings, application_cls=application_cls)

    @mcp.tool(
        description=(
            "Starts RFEM 6 on the local machine if it is not already running, then waits "
            "for the gRPC API to become reachable."
        ),
        annotations=WRITE_ANNOTATIONS,
    )
    def start_rfem() -> str:
        if session.is_connected:
            return "RFEM 6 is already running and API is connected."
        already_running = _is_rfem_running()
        if not already_running:
            if not os.path.exists(settings.rfem_exe):
                return (
                    f"RFEM 6 executable not found at: {settings.rfem_exe}. "
                    "Set --rfem-exe or RFEM_EXE_PATH."
                )
            try:
                subprocess.Popen([settings.rfem_exe], creationflags=subprocess.DETACHED_PROCESS)
            except Exception as exc:
                return f"Failed to start RFEM 6: {exc}"

        for index in range(22):
            time.sleep(2)
            try:
                session.get_active_app()
                elapsed = (index + 1) * 2
                if already_running:
                    return f"RFEM 6 API is now connected (waited ~{elapsed}s)."
                return f"RFEM 6 started and API connected (took ~{elapsed}s)."
            except Exception:
                continue
        if _is_rfem_running():
            return "RFEM 6 process is running but API is not yet reachable."
        return "RFEM 6 could not be started. Check the installation path."

    @mcp.tool(description="Returns RFEM MCP server health status.", annotations=READ_ANNOTATIONS)
    def health_check() -> str:
        return json.dumps(
            {
                "server_version": "2.14.6-opendesign",
                "rfem_process_running": _is_rfem_running(),
                "rfem_api_connected": session.is_connected,
                "script_tool_enabled": settings.enable_script_tool,
                "auth_required": settings.require_auth,
            },
            ensure_ascii=False,
            indent=2,
        )

    @mcp.tool(
        description="Close all open RFEM models without saving changes.",
        annotations=WRITE_ANNOTATIONS,
    )
    def close_all_models() -> str:
        try:
            session.get_active_app().close_all_models(save_changes=False)
            return "All models were closed"
        except Exception as exc:
            return f"Error when trying to close all models {exc}"

    @mcp.tool(description="Create a new RFEM model.", annotations=WRITE_ANNOTATIONS)
    def create_model(model_name: str) -> str:
        try:
            session.get_active_app().create_model(name=model_name)
            return f"Model {model_name} was created"
        except Exception as exc:
            return f"Error creating model {exc}"

    @mcp.tool(
        description="List Dlubal pydantic schema object names available to structured tools.",
        annotations=READ_ANNOTATIONS,
    )
    def list_dlubal_api_files() -> str:
        return list_api_files()

    @mcp.tool(
        description="Return JSON schema for one or more Dlubal pydantic schema object paths.",
        annotations=READ_ANNOTATIONS,
    )
    def get_pydantic_schema(path_list: list[str]) -> dict[str, Any] | list[dict[str, Any]]:
        schemas = []
        errors = []
        for path in path_list:
            try:
                schemas.append(load_pydantic_schema(path))
            except Exception as exc:
                errors.append(f"{path}: {exc}")
        if errors:
            return {
                "message": f"Successfully fetched {len(schemas)} schemas; failed {len(errors)}.",
                "errors": errors,
                "schemas": schemas,
            }
        return schemas[0] if len(schemas) == 1 else schemas

    @mcp.tool(
        description="Return RFEM object IDs for a Dlubal ObjectType enum value.",
        annotations=READ_ANNOTATIONS,
    )
    def get_object_id_list(object_type_enum: int):
        try:
            return session.get_active_app().get_object_id_list(object_type=object_type_enum)
        except Exception as exc:
            return f"Error when trying to get object IDs: {exc}"

    @mcp.tool(
        description="Read one RFEM object by number and Dlubal schema path.",
        annotations=READ_ANNOTATIONS,
    )
    def get_object(no: int, pathname: str):
        try:
            msg_class = get_msg_class(pathname)
            obj = session.get_active_app().get_object(msg_class(no=no))
            return str(obj)
        except Exception as exc:
            return f"Error when trying to get object {exc}"

    @mcp.tool(
        description="Read multiple RFEM objects by number and Dlubal schema path.",
        annotations=READ_ANNOTATIONS,
    )
    def get_object_list(object_identifiers: list[dict[str, Any]]) -> str:
        retrieved = []
        errors = []
        app = session.get_active_app()
        for index, item in enumerate(object_identifiers):
            try:
                no = item.get("no")
                pathname = item.get("pathname")
                if no is None or pathname is None:
                    raise ValueError("Each item must contain 'no' and 'pathname'.")
                msg_class = get_msg_class(pathname)
                retrieved.append(str(app.get_object(msg_class(no=no))))
            except Exception as exc:
                errors.append(f"item {index}: {exc}")
        return _summary("read", len(object_identifiers), len(retrieved), errors, retrieved)

    @mcp.tool(
        description="Create one RFEM object from structured Dlubal object data.",
        annotations=WRITE_ANNOTATIONS,
    )
    def create_object(request: dict[str, Any], pathname: str) -> str:
        return _write_object(session, "create", request, pathname)

    @mcp.tool(
        description="Update one RFEM object from structured Dlubal object data.",
        annotations=WRITE_ANNOTATIONS,
    )
    def update_object(request: dict[str, Any], pathname: str) -> str:
        return _write_object(session, "update", request, pathname)

    @mcp.tool(
        description="Delete one RFEM object from structured Dlubal object data.",
        annotations=WRITE_ANNOTATIONS,
    )
    def delete_object(request: dict[str, Any], pathname: str) -> str:
        return _write_object(session, "delete", request, pathname)

    @mcp.tool(
        description="Create multiple RFEM objects from structured Dlubal object data.",
        annotations=WRITE_ANNOTATIONS,
    )
    def create_object_list(object_data_list: list[dict[str, Any]]) -> str:
        return _write_object_list(session, "create", object_data_list)

    @mcp.tool(
        description="Update multiple RFEM objects from structured Dlubal object data.",
        annotations=WRITE_ANNOTATIONS,
    )
    def update_object_list(object_data_list: list[dict[str, Any]]) -> str:
        return _write_object_list(session, "update", object_data_list)

    @mcp.tool(
        description="Delete multiple RFEM objects from structured Dlubal object data.",
        annotations=WRITE_ANNOTATIONS,
    )
    def delete_object_list(object_data_list: list[dict[str, Any]]) -> str:
        return _write_object_list(session, "delete", object_data_list)

    if settings.enable_script_tool:
        _register_script_tool(mcp, session)

    return mcp


def _register_script_tool(mcp, session: RFEMSession) -> None:
    @mcp.tool(
        description=(
            "executes Python code with a pre-connected RFEM application. This is a high-risk "
            "escape hatch for advanced RFEM API workflows; prefer structured object tools."
        ),
        annotations=WRITE_ANNOTATIONS,
    )
    def run_rfem_script(code: str) -> str:
        return execute_rfem_script(code, session)


def _write_object(
    session: RFEMSession,
    operation: str,
    request: dict[str, Any],
    pathname: str,
) -> str:
    try:
        app = session.get_active_app()
        message = _message_from_request(request, pathname)
        _apply_write(app, operation, message)
        return f"Object {operation}d successfully"
    except Exception as exc:
        return f"Error trying to {operation} object: {exc}"


def _write_object_list(
    session: RFEMSession,
    operation: str,
    object_data_list: list[dict[str, Any]],
) -> str:
    app = session.get_active_app()
    success_count = 0
    errors = []
    for index, item in enumerate(object_data_list):
        try:
            pathname = item.get("pathname")
            request = item.get("request")
            if not pathname or not isinstance(request, dict):
                raise ValueError("Each item must contain 'pathname' and object 'request'.")
            message = _message_from_request(request, pathname)
            _apply_write(app, operation, message)
            success_count += 1
        except Exception as exc:
            errors.append(f"item {index}: {exc}")
    if not errors:
        return f"Successfully {operation}d all {len(object_data_list)} objects."
    return (
        f"Process completed. Successfully {operation}d: "
        f"{success_count}/{len(object_data_list)}. Errors: [{'; '.join(errors)}]"
    )


def _message_from_request(request: dict[str, Any], pathname: str):
    message, pydantic_object = pull_dependencies(pathname)
    filled = pydantic_object(**request)
    parse_dict_to_message(filled.model_dump(exclude_none=True), message)
    return message


def _apply_write(app, operation: str, message) -> None:
    if operation == "create":
        app.create_object(message)
    elif operation == "update":
        app.update_object(message)
    elif operation == "delete":
        app.delete_object(message)
    else:
        raise ValueError(f"Unsupported RFEM write operation: {operation}")


def _summary(
    action: str,
    total: int,
    success_count: int,
    errors: list[str],
    payload: list[str],
) -> str:
    summary = f"Processed {total} items. {action}: {success_count}. failures: {len(errors)}."
    if payload:
        summary += f"\nObjects: [{'; '.join(payload)}]"
    if errors:
        summary += f"\nErrors: [{'; '.join(errors)}]"
    return summary


def _is_rfem_running() -> bool:
    try:
        result = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq RFEM6.exe", "/NH"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return "RFEM6.exe" in result.stdout
    except Exception:
        return False
