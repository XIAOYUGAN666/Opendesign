from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from src.agent.plugins import run_scope
from src.agent.plugins.admission.run_scope import capture_run_scope
from src.agent.plugins.configuration.service import PreferenceService
from src.agent.plugins.mcp.session_pool import ServerBinding
from src.agent.graphs import plugin_subagent as graph
from src.agent.subagents.collaboration.definition import load_roles
from src.agent.subagents.collaboration.snapshot import AdmittedRole


ROLE = b"""---
name: rhino-inspector
description: Inspect the active Rhino model.
tools: mcp__rhino__get_context, mcp__rhino__capture_viewport
model: inherit
---

Inspect the viewport.
"""
ROLE_PATH = "agents/rhino-inspector.md"


def manifest(*paths):
    return {"extensions": {"ai.opendesign.desktop": {
        "agents": {"schemaVersion": 1, "files": list(paths)}
    }}}


def test_reads_only_declared_roles_and_maps_tool_identities():
    assert load_roles({}, {"rhino": {}}, {}.__getitem__) == ()
    role, = load_roles(manifest(ROLE_PATH), {"rhino": {}}, {ROLE_PATH: ROLE}.__getitem__)
    assert role.name == "rhino-inspector"
    assert role.instructions == "Inspect the viewport."
    assert role.model == "inherit"
    assert [(tool.server, tool.name) for tool in role.tools] == [
        ("rhino", "get_context"), ("rhino", "capture_viewport"),
    ]


@pytest.mark.parametrize(
    ("paths", "files"),
    [
        ((ROLE_PATH, ROLE_PATH), {ROLE_PATH: ROLE}),
        (("agents/../rhino-inspector.md",), {}),
        ((ROLE_PATH,), {}),
        ((ROLE_PATH,), {ROLE_PATH: ROLE.replace(b"mcp__rhino__", b"mcp__foreign__")}),
        ((ROLE_PATH,), {ROLE_PATH: ROLE.replace(b"model: inherit", b"hooks: enabled")}),
        ((ROLE_PATH,), {ROLE_PATH: ROLE.replace(b"model: inherit", b"name: rhino-inspector\nmodel: inherit")}),
    ],
)
def test_rejects_uncontained_or_ambiguous_role_declarations(paths, files):
    with pytest.raises((ValueError, KeyError)):
        load_roles(manifest(*paths), {"rhino": {}}, files.__getitem__)


def test_same_named_roles_and_tools_keep_their_package_identity():
    role, = load_roles(manifest(ROLE_PATH), {"rhino": {}}, {ROLE_PATH: ROLE}.__getitem__)
    first = AdmittedRole("one@official", "1.0.0", "instance-one", role)
    second = AdmittedRole("two@official", "1.0.0", "instance-two", role)
    matching = SimpleNamespace(connector_instance_id="instance-one.rhino", native_tool_name="get_context")
    other_package = SimpleNamespace(connector_instance_id="instance-two.rhino", native_tool_name="get_context")
    different_tool = SimpleNamespace(connector_instance_id="instance-one.rhino", native_tool_name="zoom_to")
    catalog = SimpleNamespace(tools_by_adapter_name={
        "one": matching, "two": other_package, "unlisted": different_tool,
    })
    assert first.id != second.id
    assert first.tool_entries(catalog) == (matching,)
    assert second.tool_entries(catalog) == (other_package,)


def test_role_preference_depends_on_parent_and_is_erased_with_uninstall(tmp_path):
    path = tmp_path / "test-preferences.toml"
    store = PreferenceService(path)
    plugin = ("plugin", "official", "rhino")
    role = ("subagent", "rhino@official", "rhino-inspector")
    with pytest.raises(ValueError, match="invalidPreference"):
        store.save_preference(role, False, 0)
    store.save_preference(plugin, True, 0)
    store.save_preference(role, False, 1)
    store.save_preference(plugin, False, 2)
    assert PreferenceService(path).read().values[role] is False
    with pytest.raises(ValueError, match="invalidPreference"):
        store.save_preference(role, True, 3)
    store.save_preference(plugin, True, 3)
    assert store.read().values[role] is False
    store.clear_plugin("official", "rhino")
    assert role not in PreferenceService(path).read().values


@pytest.mark.asyncio
async def test_plugin_child_waits_for_its_cold_connector_only(monkeypatch):
    rfem = ServerBinding("rfem-install", "0.2.2", "rfem", "", "dlubal-rfem@official")
    rhino = ServerBinding("rhino-install", "0.1.28", "rhino", "", "rhino@official")
    tools = {"health_check": object()}
    status = {rfem: {"ready": False}, rhino: {"ready": False}}

    async def finish_startup(_thread, bindings):
        assert bindings == {rfem}
        status[rfem] = {"ready": True, "tools": tools}

    pool = SimpleNamespace(
        read_thread_status=lambda _: status,
        wait_for=finish_startup,
    )
    task = SimpleNamespace(
        id=uuid4(),
        logical_turn_id=None,
        role_id="dlubal-rfem@official:rfem-analyst",
        allowed_tools=(
            SimpleNamespace(connector="rfem-install.rfem", name="health_check", schema_digest="fingerprint"),
        ),
        workspace_id=uuid4(),
        workspace_binding_version=1,
        permission_profile="full_access",
        permission_profile_revision=1,
    )

    async def capture(thread_id, _run, *, tool_limit, plugin_references=()):
        assert tool_limit == {("rfem-install.rfem", "health_check"): "fingerprint"}
        catalog = await capture_run_scope(pool, str(thread_id), 1, plugin_references)
        return SimpleNamespace(reference="ps_" + "a" * 32, catalog=catalog)

    @asynccontextmanager
    async def borrow(scope):
        yield scope.catalog

    monkeypatch.setattr(run_scope, "capture_logical_scope", capture)
    monkeypatch.setattr(run_scope, "borrow_logical_catalog", borrow)
    monkeypatch.setattr(graph, "authorized_task", AsyncMock(return_value=task))
    monkeypatch.setattr(graph, "_role_for_task", lambda _: SimpleNamespace(instructions="Inspect RFEM."))
    monkeypatch.setattr(graph, "load_model_environment", lambda: None)
    monkeypatch.setattr(graph, "_graph", lambda _environment, **kwargs: kwargs["catalog"])

    async with graph.plugin_subagent({}, SimpleNamespace(execution_runtime=object())) as catalog:
        assert catalog.servers == {rfem: tools}
