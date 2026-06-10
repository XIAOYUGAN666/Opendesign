from __future__ import annotations

from app.integrations.dlubal.rfem_mcp_server.rfem.schema_resolver import (
    list_dlubal_api_files,
    load_schema,
)


def register_schema_resources(mcp) -> None:
    @mcp.resource("rfem://schemas")
    def rfem_schemas() -> dict:
        return {"files": list_dlubal_api_files()}

    @mcp.resource("rfem://schema/{path}")
    def rfem_schema(path: str) -> dict:
        return {"path": path, "schema": load_schema(path)}
