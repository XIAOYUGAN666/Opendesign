from __future__ import annotations

from typing import Any

from app.integrations.dlubal.rfem_mcp_server.responses import error_result, success_result
from app.integrations.dlubal.rfem_mcp_server.rfem.object_codec import decode_object, encode_object
from app.integrations.dlubal.rfem_mcp_server.rfem.schema_resolver import message_class
from app.integrations.dlubal.rfem_mcp_server.tools.lifecycle import READ, WRITE, _with_rfem_lock

_COMMON_OBJECT_TYPE_ENUMS = {
    "material": 21,
    "cross_section": 22,
    "cross-section": 22,
    "node": 24,
    "line": 26,
    "member": 27,
    "nodal_support": 37,
    "nodal-support": 37,
    "static_analysis_settings": 170,
    "static-analysis-settings": 170,
    "load_case": 164,
    "load-case": 164,
    "member_load": 194,
    "member-load": 194,
}


def resolve_object_type_enum(
    *,
    object_type: int | str | None = None,
    object_type_enum: int | str | None = None,
    type_name: int | str | None = None,
) -> int:
    raw = object_type_enum if object_type_enum is not None else object_type
    if raw is None:
        raw = type_name
    if raw is None:
        raise ValueError("Provide object_type_enum, object_type, or type.")
    if isinstance(raw, int):
        return raw

    text = str(raw).strip()
    if not text:
        raise ValueError("Object type must not be empty.")
    if text.isdigit():
        return int(text)

    normalized = text.lower().replace(" ", "_")
    if normalized in _COMMON_OBJECT_TYPE_ENUMS:
        return _COMMON_OBJECT_TYPE_ENUMS[normalized]
    if normalized.startswith("object_type_"):
        common_name = normalized.removeprefix("object_type_")
        if common_name in _COMMON_OBJECT_TYPE_ENUMS:
            return _COMMON_OBJECT_TYPE_ENUMS[common_name]

    enum_name = normalized.upper().replace("-", "_")
    if not enum_name.startswith("OBJECT_TYPE_"):
        enum_name = f"OBJECT_TYPE_{enum_name}"
    try:
        from dlubal.api.rfem import object_type_pb2

        return int(object_type_pb2.ObjectType.Value(enum_name))
    except Exception as exc:
        raise ValueError(f"Unknown RFEM object type: {text}") from exc


def _call_app_operation(app, operation: str, obj):
    method = getattr(app, f"{operation}_object")
    return method(obj)


def register_object_tools(mcp, session, execution_lock) -> None:
    @mcp.tool(
        description=(
            "Return RFEM object IDs. Accepts object_type_enum as a Dlubal ObjectType "
            "integer/name, or friendly object_type/type values like node, material, "
            "cross_section, line, member, nodal_support, load_case, and member_load."
        ),
        annotations=READ,
    )
    def get_object_id_list(
        object_type_enum: int | str | None = None,
        object_type: int | str | None = None,
        type: int | str | None = None,
    ):
        try:
            enum_value = resolve_object_type_enum(
                object_type_enum=object_type_enum,
                object_type=object_type,
                type_name=type,
            )
            result = session.get_active_app().get_object_id_list(object_type=enum_value)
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
