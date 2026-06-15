from __future__ import annotations

from langchain_core.tools import tool

from app.agent.capabilities.catalog import (
    CapabilityCatalog,
    describe_tool,
    is_legacy_deep_agent_replaced_tool,
    is_mcp_tool,
)


@tool
def public_status() -> str:
    """Return public status information."""

    return "ok"


@tool
def write_todos() -> str:
    """Write a todo list."""

    return "ok"


def test_catalog_records_descriptors_and_infers_mcp_metadata(monkeypatch):
    catalog = CapabilityCatalog()
    descriptor = catalog.register(
        public_status,
        source="builtin",
        group="status",
        risk_level="read",
        read_only=True,
        enabled_by_default=True,
    )

    assert descriptor.name == "public_status"
    assert descriptor.source == "builtin"
    assert descriptor.group == "status"
    assert descriptor.risk_level == "read"
    assert descriptor.read_only is True
    assert descriptor.enabled_by_default is True
    assert catalog.tools == [public_status]
    assert catalog.descriptors_by_name() == {"public_status": descriptor}
    assert is_legacy_deep_agent_replaced_tool(write_todos)

    monkeypatch.setattr(
        public_status,
        "metadata",
        {
            "connector_id": "rfem",
            "canonical_name": "mcp__rfem__get_model",
            "read_only": True,
        },
    )
    mcp_descriptor = describe_tool(public_status)

    assert is_mcp_tool(public_status)
    assert mcp_descriptor.source == "mcp"
    assert mcp_descriptor.group == "rfem"
    assert mcp_descriptor.risk_level == "read"
    assert mcp_descriptor.read_only is True
