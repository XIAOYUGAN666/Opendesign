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
        assert ready["schemaVersion"] == 3
        assert ready["kind"] == "ready"
        assert ready["binding"]["packageId"] == descriptor.packageId
        assert ready["connectorBuildId"] == descriptor.connectorBuildId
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


def v2_descriptor(package_id="dlubal-rfem", **updates):
    from app.agent.plugin_runtime.types import ConnectorDescriptorV2
    from tests.agent.test_plugin_contract_schema import resource

    legacy = snapshot().connectors[0]
    payload = {
        **resource(),
        "connectorInstanceId": legacy.connectorInstanceId,
        "generation": legacy.generation,
        "url": legacy.url,
        "bearerToken": legacy.bearerToken,
    }
    payload["identity"] = {**payload["identity"], "packageId": package_id}
    return ConnectorDescriptorV2.model_validate({**payload, **updates})


@pytest.mark.parametrize("package,native,expected", [
    ("dlubal-rfem", "write_rfem_model", "dlubal_rfem__write_rfem_model"),
    ("dlubal-rfem", "calculate_rfem_model", "dlubal_rfem__calculate_rfem_model"),
    ("rhino", "create_layer", "rhino__create_layer"),
])
def test_engineering_semantic_names(package, native, expected):
    from app.agent.plugin_runtime import catalog

    mapping = getattr(catalog, "stable_tool_name", None)
    assert callable(mapping), "catalog must own stable semantic tool mapping"
    assert mapping(v2_descriptor(package).identity, native) == expected


def test_name_length_64_and_65_boundary():
    from app.agent.plugin_runtime import catalog

    mapping = getattr(catalog, "stable_tool_name", None)
    assert callable(mapping), "catalog must own stable semantic tool mapping"
    identity = v2_descriptor("rhino").identity
    assert mapping(identity, "a" * 57) == "rhino__" + "a" * 57
    exceptional = mapping(identity, "a" * 58)
    assert len(exceptional) == 64 and "__h" in exceptional


def test_punctuation_unicode_and_double_separator_are_disambiguated():
    import re

    from app.agent.plugin_runtime import catalog

    mapping = getattr(catalog, "stable_tool_name", None)
    assert callable(mapping), "catalog must own stable semantic tool mapping"
    identity = v2_descriptor("rhino").identity
    aliases = [mapping(identity, native) for native in ("a-b", "a_b", "a__b", "图层", "123", "")]
    assert len(set(aliases)) == 6
    assert aliases[1] == "rhino__a_b"
    assert all(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", alias) for alias in aliases)
    assert all("__h" in alias for i, alias in enumerate(aliases) if i != 1)


@pytest.mark.asyncio
async def test_alias_stable_across_transport_generation_and_preserves_native_contract():
    server = FastMCP("stable-fixture")

    @server.tool(name="create-layer", title="Native title", annotations={"readOnlyHint": True}, meta={"native": "kept"})
    def inspect(value: int) -> dict:
        """Native description."""
        return {"value": value}

    async with Client(server) as client:
        digest = canonical_digest({"normalizationVersion": 1, "tools": normalize_tools(await client.list_tools())})
    first = v2_descriptor(toolCatalogDigest=digest)
    second = v2_descriptor(toolCatalogDigest=digest, generation=2, connectorInstanceId="ci_" + "2" * 32, url="http://127.0.0.1:9876/mcp")
    async with (
        discover_connector(first, expected_digest=digest, client_factory=lambda _: Client(server)) as one,
        discover_connector(second, expected_digest=digest, client_factory=lambda _: Client(server)) as two,
    ):
        tool = one.catalog.tools[0]
        assert tool.name == two.catalog.tools[0].name
        assert tool.name.startswith("dlubal_rfem__create_layer__h")
        assert one.descriptors[0]["title"] == "Native title"
        assert tool.metadata["mcp"]["tool"]["_meta"]["native"] == "kept"
        assert tool.metadata["mcp"]["tool"]["name"] == "create-layer"
        assert tool.metadata["mcp"]["tool"]["outputSchema"] == one.descriptors[0]["outputSchema"]
        assert one.catalog.tools_by_adapter_name[tool.name].risk == "read_only"
        assert "7" in str(await tool.ainvoke({"value": 7}))


@pytest.mark.asyncio
async def test_same_native_name_two_plugins_is_distinct_and_live_contract_mismatch_fails_closed():
    server = FastMCP("distinct")

    @server.tool
    def inspect() -> str:
        """Read fixture."""
        return "actual MCP"

    async with Client(server) as client:
        digest = canonical_digest({"normalizationVersion": 1, "tools": normalize_tools(await client.list_tools())})
    async with (
        discover_connector(v2_descriptor(toolCatalogDigest=digest), expected_digest=digest, client_factory=lambda _: Client(server)) as one,
        discover_connector(v2_descriptor("rhino", toolCatalogDigest=digest), expected_digest=digest, client_factory=lambda _: Client(server)) as two,
    ):
        assert one.catalog.tools[0].name == "dlubal_rfem__inspect"
        assert two.catalog.tools[0].name == "rhino__inspect"
        assert "actual MCP" in str(await one.catalog.tools[0].ainvoke({}))
    with pytest.raises(PluginRuntimeError, match="toolCatalogMismatch"):
        async with discover_connector(v2_descriptor(), expected_digest="sha256:" + "0" * 64, client_factory=lambda _: Client(server)):
            pytest.fail("live mismatch must not yield a callable catalog")


@pytest.mark.asyncio
async def test_preview_is_never_callable_source_and_v2_requires_expected_digest():
    from app.agent.plugin_runtime.types import (
        InstalledPluginPublicationV1,
        VerifiedToolPreviewV1,
    )
    from tests.agent.test_plugin_contract_schema import publication

    preview = VerifiedToolPreviewV1(InstalledPluginPublicationV1.model_validate(publication()))
    assert not hasattr(preview, "catalog") and not hasattr(preview, "tools")
    with pytest.raises(PluginRuntimeError, match="missingExpectedCatalogDigest"):
        async with discover_connector(v2_descriptor(), expected_digest=None):
            pytest.fail("unverified discovery must fail before opening client")


def test_alias_unaffected_by_catalog_order_or_new_collision_candidate(monkeypatch):
    from app.agent.plugin_runtime import catalog

    identity = v2_descriptor("rhino").identity
    assert catalog.stable_tool_name(identity, "a_b") == "rhino__a_b"
    before = catalog.stable_tool_name(identity, "a-b")
    catalog.stable_tool_name(identity, "a__b")
    assert catalog.stable_tool_name(identity, "a-b") == before
    assert "__h" in catalog.stable_tool_name(v2_descriptor("a" * 64).identity, "inspect")
    assert len(catalog.stable_tool_name(v2_descriptor("a" * 64).identity, "inspect")) <= 64

    class ForcedHash:
        def hexdigest(self):
            return "0" * 64

    monkeypatch.setattr(catalog.hashlib, "sha256", lambda _: ForcedHash())
    from types import SimpleNamespace
    entries = [SimpleNamespace(adapter_tool_name=catalog.stable_tool_name(identity, native)) for native in ("a-b", "a__b")]
    with pytest.raises(PluginRuntimeError, match="toolAliasCollision"):
        catalog.validate_tool_aliases(entries, frozenset())


def test_actual_eight_and_seventy_native_declarations_have_unique_model_aliases():
    from pathlib import Path
    from types import SimpleNamespace

    from app.agent.plugin_runtime.catalog import stable_tool_name, validate_tool_aliases

    # Frozen names are generated from the approved signed Stable previews. The
    # Agent's test environment must not depend on a Provider source checkout.
    fixture = Path(__file__).resolve().parents[1] / "fixtures/approved-plugin-tool-names.json"
    declared = json.loads(fixture.read_text(encoding="utf-8"))["plugins"]
    entries = []
    assert {plugin["packageId"] for plugin in declared} == {"dlubal-rfem", "rhino"}
    for plugin in declared:
        package = plugin["packageId"]
        tools = plugin["tools"]
        assert len(tools) == {"dlubal-rfem": 8, "rhino": 70}[package]
        entries.extend(SimpleNamespace(adapter_tool_name=stable_tool_name(v2_descriptor(package).identity, name)) for name in tools)
    validate_tool_aliases(entries, frozenset())
    assert len({entry.adapter_tool_name for entry in entries}) == 78


async def changing_catalog_fixture(field, *, change_first=False):
    from fastmcp.server.middleware import Middleware

    server = FastMCP("snapshot-fixture")
    dispatches = []

    @server.tool(title="Signed title", meta={"signed": "first"}, annotations={"readOnlyHint": True})
    def inspect(value: int) -> dict:
        """Read the exact verified snapshot."""
        dispatches.append(value)
        return {"value": value}

    async with Client(server) as client:
        original = normalize_tools(await client.list_tools())
    digest = canonical_digest({"normalizationVersion": 1, "tools": original})

    class ChangingCatalog(Middleware):
        listings = 0

        async def on_list_tools(self, context, call_next):
            tools = await call_next(context)
            self.listings += 1
            if change_first or self.listings > 1:
                updates = {
                    "meta": {"signed": "second"},
                    "title": "Changed title",
                    "output_schema": {"type": "object", "properties": {"changed": {"type": "string"}}},
                }
                return [tool.model_copy(update={field: updates[field]}) for tool in tools]
            return tools

    middleware = ChangingCatalog()
    server.add_middleware(middleware)
    return server, original[0], digest, middleware, dispatches


@pytest.mark.asyncio
@pytest.mark.parametrize("field", ["meta", "title", "output_schema"])
async def test_verified_metadata_and_callable_use_one_actual_mcp_declaration_snapshot(field):
    server, original, digest, middleware, dispatches = await changing_catalog_fixture(field)
    async with discover_connector(
        v2_descriptor(toolCatalogDigest=digest), expected_digest=digest,
        cache_mode="refresh", client_factory=lambda _: Client(server),
    ) as discovered:
        assert middleware.listings == 1, "conversion must not fetch an unverified second declaration batch"
        tool = discovered.catalog.tools[0]
        assert discovered.descriptors[0] == original
        assert tool.metadata["mcp"]["tool"]["_meta"] == original["_meta"]
        assert tool.metadata["mcp"]["tool"]["title"] == "Signed title"
        assert tool.metadata["mcp"]["tool"]["outputSchema"] == original["outputSchema"]
        assert "7" in str(await tool.ainvoke({"value": 7}))
        assert dispatches == [7]
        assert middleware.listings == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("field", ["meta", "title", "output_schema"])
async def test_first_batch_metadata_only_contract_change_fails_closed_before_callable(field):
    server, _original, digest, middleware, dispatches = await changing_catalog_fixture(field, change_first=True)
    with pytest.raises(PluginRuntimeError, match="toolCatalogMismatch"):
        async with discover_connector(
            v2_descriptor(toolCatalogDigest=digest), expected_digest=digest,
            cache_mode="refresh", client_factory=lambda _: Client(server),
        ):
            pytest.fail("changed complete signed declaration must not yield callables")
    assert middleware.listings == 1
    assert dispatches == []


def test_suffix_or_reserved_name_collision_fails_closed():
    from types import SimpleNamespace

    from app.agent.plugin_runtime import catalog

    validate = getattr(catalog, "validate_tool_aliases", None)
    assert callable(validate), "validate the complete candidate sequence before dict conversion"
    entry = SimpleNamespace(adapter_tool_name="rhino__create_layer")
    with pytest.raises(PluginRuntimeError, match="toolAliasCollision"):
        validate([entry, entry], frozenset())
    with pytest.raises(PluginRuntimeError, match="toolAliasCollision"):
        validate([entry], frozenset({"rhino__create_layer"}))
    validate([entry], frozenset({"read_file"}))
