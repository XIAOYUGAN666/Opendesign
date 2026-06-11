from __future__ import annotations

from types import SimpleNamespace

import pytest
from langchain_core.tools import tool

from app.agent.deep.context import OpenDesignRunContext
from app.agent.deep.mcp import (
    McpToolBundle,
    enabled_mcp_snapshot,
    filter_tools_for_context,
)


@tool
def read_rfem_model() -> str:
    """Read RFEM model."""
    return "model"


@tool
def write_rfem_model() -> str:
    """Write RFEM model."""
    return "written"


def test_enabled_mcp_snapshot_is_stable_and_serializable() -> None:
    context = OpenDesignRunContext(
        user_id="user-a",
        project_id="project-a",
        model="mock:assistant",
        enabled_mcp_servers=("rfem", "knowledge"),
        enabled_tool_groups=("rfem.read",),
    )

    assert enabled_mcp_snapshot(context) == {
        "enabled_mcp_servers": ["rfem", "knowledge"],
        "enabled_tool_groups": ["rfem.read"],
    }


def test_filter_tools_for_context_keeps_allowed_groups() -> None:
    read_rfem_model.metadata = {"mcp_server": "rfem", "tool_group": "rfem.read"}
    write_rfem_model.metadata = {"mcp_server": "rfem", "tool_group": "rfem.write"}
    context = OpenDesignRunContext(
        enabled_mcp_servers=("rfem",),
        enabled_tool_groups=("rfem.read",),
    )

    selected = filter_tools_for_context([read_rfem_model, write_rfem_model], context)

    assert [tool.name for tool in selected] == ["read_rfem_model"]


@pytest.mark.asyncio
async def test_mcp_tool_bundle_indexes_tools_by_name() -> None:
    bundle = McpToolBundle([read_rfem_model])
    assert bundle.tool_names == {"read_rfem_model"}
    assert bundle.tool_by_name("read_rfem_model") is read_rfem_model
