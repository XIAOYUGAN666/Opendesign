import pytest
from fastmcp import Client, FastMCP

from app.agent.plugin_runtime.discovery import (
    canonical_digest,
    classify_risk,
    discover_connector,
    normalize_tools,
)
from app.agent.plugin_runtime.registry import PluginRuntimeError
from tests.agent.test_plugin_registry import snapshot


@pytest.mark.asyncio
async def test_official_adapter_namespace_metadata_and_full_digest_drift():
    server = FastMCP("fixture")

    @server.tool(annotations={"readOnlyHint": True, "destructiveHint": False})
    def inspect(value: int) -> dict:
        """Read the fixture."""
        return {"value": value}

    descriptor = snapshot().connectors[0]
    async with discover_connector(
        descriptor, expected_digest=None, client_factory=lambda _: Client(server)
    ) as discovered:
        tool = discovered.catalog.tools[0]
        assert tool.name == descriptor.connectorInstanceId + "_inspect"
        assert discovered.catalog.tools_by_adapter_name[tool.name].risk == "read_only"
        assert "mcp" in tool.metadata
        assert "value" in str(await tool.ainvoke({"value": 7}))
        digest = discovered.digest
    descriptor = descriptor.model_copy(update={"toolCatalogDigest": digest})
    async with discover_connector(
        descriptor, client_factory=lambda _: Client(server)
    ) as discovered:
        assert discovered.digest == digest

    @server.tool
    def added() -> str:
        return "unexpected capability"

    with pytest.raises(PluginRuntimeError, match="toolCatalogMismatch"):
        async with discover_connector(
            descriptor, client_factory=lambda _: Client(server)
        ):
            pytest.fail("drifting connector accepted")


@pytest.mark.parametrize(
    "annotations,expected",
    [
        ({}, "unknown"),
        ({"readOnlyHint": True}, "unknown"),
        ({"read_only_hint": True, "destructive_hint": True}, "unknown"),
        ({"read_only_hint": True, "destructive_hint": False}, "read_only"),
        ({"read_only_hint": False, "destructive_hint": False}, "write"),
        ({"read_only_hint": False, "destructive_hint": True}, "destructive"),
    ],
)
def test_modern_annotations_are_advisory_and_contradictions_fail_closed(
    annotations, expected
):
    assert classify_risk({"mcp": {"tool": {"annotations": annotations}}}) == expected
    assert classify_risk({"annotations": annotations}) == "unknown"


def test_signed_digest_includes_complete_mcp_tool_identity():
    class Tool:
        def __init__(self, title):
            self.title = title

        def model_dump(self, **_):
            return {
                "name": "inspect",
                "title": self.title,
                "description": "Read.",
                "inputSchema": {"type": "object"},
                "_meta": {"fastmcp": {"tags": []}},
            }

    first = canonical_digest(
        {"normalizationVersion": 1, "tools": normalize_tools([Tool("First")])}
    )
    second = canonical_digest(
        {"normalizationVersion": 1, "tools": normalize_tools([Tool("Second")])}
    )
    assert first != second
