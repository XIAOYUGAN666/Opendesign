import json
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


def test_fixture_tools_are_real_mcp_declared():
    from tests.fixtures.managed_plugin_fixture import typed_fixture_declarations

    assert {tool["name"] for tool in typed_fixture_declarations()} == {
        "echo",
        "synthetic_write",
    }


@pytest.mark.asyncio
async def test_fixture_metadata_discovery_matches_typed_source_and_rejects_all_calls():
    from tests.fixtures.managed_plugin_fixture import (
        managed_fixture,
        typed_fixture_declarations,
    )

    async with managed_fixture() as (descriptor, state, ready):
        assert ready["schemaVersion"] == 2
        async with discover_connector(descriptor) as discovered:
            assert list(discovered.descriptors) == typed_fixture_declarations()
            assert {
                entry.native_tool_name: entry.risk
                for entry in discovered.catalog.tools_by_adapter_name.values()
            } == {"echo": "read_only", "synthetic_write": "write"}
            from app.agent.plugin_runtime.connections import create_plugin_client

            async with create_plugin_client(descriptor) as client:
                for name in ("echo", "synthetic_write"):
                    result = await client.call_tool(
                        name,
                        {"value": "metadata must not execute"},
                        raise_on_error=False,
                    )
                    assert result.is_error is True
                    assert result.content[0].text == f"Error calling tool '{name}'"
            for entry in discovered.catalog.tools_by_adapter_name.values():
                call_id = "call_" + entry.native_tool_name
                message = await entry.tool.ainvoke(
                    {
                        "name": entry.tool.name,
                        "args": {"value": "metadata must not execute"},
                        "id": call_id,
                        "type": "tool_call",
                    }
                )
                assert message.status == "error"
                assert message.tool_call_id == call_id
                assert message.name == entry.tool.name
        assert not list(state.iterdir())


@pytest.mark.asyncio
async def test_two_fixture_plugins_same_echo_are_distinguished_and_execution_is_isolated():
    from tests.fixtures.managed_plugin_fixture import managed_fixture

    async with managed_fixture(mode="execution") as (first, first_state, _):
        async with managed_fixture(
            mode="execution", package_id="fixture-secondary"
        ) as (second, second_state, _):
            assert first.packageId != second.packageId
            async with (
                discover_connector(first) as one,
                discover_connector(second) as two,
            ):
                first_echo = one.catalog.tools_by_adapter_name[
                    first.connectorInstanceId + "_echo"
                ]
                second_echo = two.catalog.tools_by_adapter_name[
                    second.connectorInstanceId + "_echo"
                ]
                assert first_echo.identity != second_echo.identity
                assert first.connectorInstanceId in str(
                    await first_echo.tool.ainvoke({"value": "one"})
                )
                assert second.connectorInstanceId in str(
                    await second_echo.tool.ainvoke({"value": "two"})
                )
                # This test explicitly authorizes only isolated synthetic fixture execution.
                await one.catalog.tools_by_adapter_name[
                    first.connectorInstanceId + "_synthetic_write"
                ].tool.ainvoke({"value": "approved"})
                assert (
                    json.loads((first_state / "synthetic-state.json").read_text())[
                        "value"
                    ]
                    == "approved"
                )
                assert not list(second_state.iterdir())
                assert sorted(path.name for path in first_state.iterdir()) == [
                    "synthetic-state.json"
                ]


def test_default_fixture_staging_is_cleaned_after_real_child_exits():
    import os
    from pathlib import Path
    import subprocess
    import sys

    env = dict(os.environ)
    env.pop("MANAGED_PLUGIN_FIXTURE_STAGED", None)
    code = "from tests.fixtures.managed_plugin_fixture import fixture_staged_root; p=fixture_staged_root(); assert p == fixture_staged_root(); assert (p/'runtime/python/python.exe').is_file(); print(p)"
    child = subprocess.run(
        [sys.executable, "-B", "-c", code],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    staged = Path(child.stdout.strip())
    owner = staged.parent.parent
    assert owner.name.startswith("managed-plugin-fixture-")
    assert not owner.exists(), (
        "test-owned default staging must disappear when its owner process exits"
    )


def test_explicit_fixture_staging_survives_real_child_exit():
    import os
    from pathlib import Path
    import subprocess
    import sys
    from tests.fixtures.managed_plugin_fixture import fixture_staged_root

    staged = fixture_staged_root()
    env = {**os.environ, "MANAGED_PLUGIN_FIXTURE_STAGED": str(staged)}
    child = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            "from tests.fixtures.managed_plugin_fixture import fixture_staged_root; print(fixture_staged_root())",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert Path(child.stdout.strip()) == staged
    assert (staged / "runtime/python/python.exe").is_file()


def test_failed_real_default_fixture_build_cleans_only_its_owned_tree(tmp_path):
    import os
    from pathlib import Path
    import subprocess
    import sys

    env = dict(os.environ)
    env.pop("MANAGED_PLUGIN_FIXTURE_STAGED", None)
    # Real builder fails its frozen uv export when uv cannot be resolved; no mock cleanup.
    env.update(PATH="", TEMP=str(tmp_path), TMP=str(tmp_path))
    code = """from pathlib import Path
import subprocess, tempfile
from tests.fixtures.managed_plugin_fixture import fixture_staged_root
try:
    fixture_staged_root()
except subprocess.CalledProcessError:
    assert not list(Path(tempfile.gettempdir()).glob('managed-plugin-fixture-*'))
    print('ownedBuildFailureCleaned')
else:
    raise AssertionError('missing uv must fail the real frozen builder')
"""
    child = subprocess.run(
        [sys.executable, "-B", "-c", code],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert child.stdout.strip() == "ownedBuildFailureCleaned"
    assert not list(tmp_path.glob("managed-plugin-fixture-*"))
