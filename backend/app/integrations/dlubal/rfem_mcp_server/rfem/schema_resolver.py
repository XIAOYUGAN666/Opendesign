from __future__ import annotations

from typing import Any

from app.integrations.dlubal.rfem_mcp_server import schema_tools


def list_dlubal_api_files() -> str:
    return schema_tools.list_dlubal_api_files()


def load_schema(pathname: str) -> dict[str, Any]:
    return schema_tools.load_pydantic_schema(pathname)


def message_class(pathname: str):
    return schema_tools.get_msg_class(pathname)


def pull_schema_dependencies(schema: dict[str, Any]) -> dict[str, Any]:
    return schema_tools.pull_dependencies(schema)
