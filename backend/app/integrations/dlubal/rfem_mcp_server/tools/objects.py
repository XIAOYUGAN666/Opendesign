from __future__ import annotations

from typing import Any

from app.integrations.dlubal.rfem_mcp_server.responses import error_result, success_result
from app.integrations.dlubal.rfem_mcp_server.rfem.object_codec import decode_object, encode_object
from app.integrations.dlubal.rfem_mcp_server.rfem.schema_resolver import message_class
from app.integrations.dlubal.rfem_mcp_server.tools.lifecycle import READ, WRITE, _with_rfem_lock


def _call_app_operation(app, operation: str, obj):
    method = getattr(app, f"{operation}_object")
    return method(obj)


def register_object_tools(mcp, session, execution_lock) -> None:
    @mcp.tool(
        description="Return RFEM object IDs for a Dlubal ObjectType enum value.",
        annotations=READ,
    )
    def get_object_id_list(object_type_enum: int):
        try:
            result = session.get_active_app().get_object_id_list(object_type=object_type_enum)
            return success_result("get_object_id_list", "Object IDs returned.", data=result)
        except Exception as exc:
            return error_result(
                "get_object_id_list",
                "读取 RFEM 对象 ID 失败。",
                code="RFEM_OPERATION_FAILED",
                detail=str(exc),
            )

    @mcp.tool(
        description="Read one RFEM object by number and Dlubal schema path.",
        annotations=READ,
    )
    def get_object(no: int, pathname: str):
        try:
            msg_class = message_class(pathname)
            obj = session.get_active_app().get_object(msg_class(no=no))
            return success_result("get_object", "Object returned.", data=encode_object(obj))
        except Exception as exc:
            return error_result(
                "get_object",
                "读取 RFEM 对象失败。",
                code="RFEM_OPERATION_FAILED",
                detail=str(exc),
            )

    @mcp.tool(
        description="Read multiple RFEM objects by number and Dlubal schema path.",
        annotations=READ,
    )
    def get_object_list(object_identifiers: list[dict[str, Any]]):
        retrieved: list[str] = []
        errors: list[str] = []
        app = session.get_active_app()
        for index, item in enumerate(object_identifiers):
            try:
                msg_class = message_class(str(item["pathname"]))
                retrieved.append(encode_object(app.get_object(msg_class(no=item["no"]))))
            except Exception as exc:
                errors.append(f"item {index}: {exc}")
        if errors:
            return error_result(
                "get_object_list",
                "部分对象读取失败。",
                code="RFEM_OPERATION_FAILED",
                detail="; ".join(errors),
                data={"retrieved": retrieved},
            )
        return success_result("get_object_list", "Objects returned.", data=retrieved)

    def register_write_tool(name: str, operation: str):
        @mcp.tool(name=name, description=f"{operation.title()} one RFEM object.", annotations=WRITE)
        def write_object(request: dict[str, Any], pathname: str):
            def run():
                obj = decode_object(request, pathname)
                result = _call_app_operation(session.get_active_app(), operation, obj)
                return success_result(name, f"{name} completed.", data=encode_object(result))

            return _with_rfem_lock(name, execution_lock, run)

    register_write_tool("create_object", "create")
    register_write_tool("update_object", "update")
    register_write_tool("delete_object", "delete")

    def register_write_list_tool(name: str, operation: str):
        @mcp.tool(
            name=name,
            description=f"{operation.title()} multiple RFEM objects.",
            annotations=WRITE,
        )
        def write_object_list(object_data_list: list[dict[str, Any]]):
            def run():
                app = session.get_active_app()
                results = []
                for item in object_data_list:
                    obj = decode_object(item["data"], item["pathname"])
                    results.append(encode_object(_call_app_operation(app, operation, obj)))
                return success_result(name, f"{name} completed.", data=results)

            return _with_rfem_lock(name, execution_lock, run)

    register_write_list_tool("create_object_list", "create")
    register_write_list_tool("update_object_list", "update")
    register_write_list_tool("delete_object_list", "delete")
