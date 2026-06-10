from __future__ import annotations

import json
from typing import Any

from langchain_core.tools import StructuredTool
from langgraph.prebuilt import InjectedState
from typing_extensions import Annotated


def build_mcp_runtime_status_tools(service: Any) -> list[StructuredTool]:
    def mcp_list_connectors() -> str:
        """List MCP connectors configured in OpenDesign."""

        return json.dumps({"items": service.list_connectors()}, ensure_ascii=False)

    def mcp_get_connector_status(connector_id: str) -> str:
        """Return status for one MCP connector."""

        return json.dumps(service.connector_view(connector_id), ensure_ascii=False)

    def mcp_get_thread_settings(state: Annotated[dict[str, Any], InjectedState]) -> str:
        """Return MCP settings snapshot for this LangGraph thread."""

        return json.dumps({"mcp": state.get("mcp") or {}}, ensure_ascii=False)

    result = [
        StructuredTool.from_function(mcp_list_connectors, name="mcp_list_connectors"),
        StructuredTool.from_function(
            mcp_get_connector_status,
            name="mcp_get_connector_status",
        ),
        StructuredTool.from_function(
            mcp_get_thread_settings,
            name="mcp_get_thread_settings",
        ),
    ]
    for tool in result:
        tool.metadata = {
            "source": "mcp_runtime",
            "readOnlyHint": True,
            "risk_level": "read",
            "enabled_by_default": True,
        }
    return result
