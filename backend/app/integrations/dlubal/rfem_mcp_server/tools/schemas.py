from __future__ import annotations

from typing import Any

from app.integrations.dlubal.rfem_mcp_server.responses import error_result, success_result
from app.integrations.dlubal.rfem_mcp_server.rfem.schema_resolver import (
    list_dlubal_api_files,
    load_schema,
)
from app.integrations.dlubal.rfem_mcp_server.tools.lifecycle import READ


def register_schema_tools(mcp) -> None:
    @mcp.tool(
        name="list_dlubal_api_files",
        description="List Dlubal pydantic schema object names available to structured tools.",
        annotations=READ,
    )
    def list_dlubal_api_files_tool():
        return success_result(
            "list_dlubal_api_files",
            "Dlubal API schema files listed.",
            data={"files": list_dlubal_api_files()},
            meta={"connector_id": "rfem", "risk_level": "read"},
        )

    @mcp.tool(
        name="get_pydantic_schema",
        description="Return JSON schema for one or more Dlubal pydantic schema object paths.",
        annotations=READ,
    )
    def get_pydantic_schema(path_list: list[str]):
        schemas: list[dict[str, Any]] = []
        errors: list[str] = []
        for path in path_list:
            try:
                schemas.append(load_schema(path))
            except Exception as exc:
                errors.append(f"{path}: {exc}")
        if errors:
            return error_result(
                "get_pydantic_schema",
                "部分 schema 获取失败。",
                code="RFEM_SCHEMA_NOT_FOUND",
                detail="; ".join(errors),
                data={"schemas": schemas},
            )
        return success_result(
            "get_pydantic_schema",
            f"已获取 {len(schemas)} 个 schema。",
            data=schemas[0] if len(schemas) == 1 else schemas,
            meta={"connector_id": "rfem", "risk_level": "read"},
        )
