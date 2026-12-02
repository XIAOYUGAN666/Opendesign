import asyncio
import json
import sys
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from deepagents import create_deep_agent
from langchain.agents.middleware import AgentMiddleware
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from langgraph.types import Command
from mcp.types import Tool, ToolAnnotations

from src.agent.approvals.middleware import ApprovalPolicyMiddleware
from src.agent.approvals.normalizer import ActionNormalizer
from src.agent.plugins import run_scope
from src.agent.plugins.admission.catalog import RunPluginCatalog
from src.agent.plugins.admission.run_scope import capture_run_scope
from src.agent.plugins.admission.tools import _guard, frozen_catalog
from src.agent.plugins.catalog import PluginIdentity, stable_tool_name
from src.agent.plugins.errors import McpToolFailure, McpToolOutcomeUnknown, PluginAdmissionError
from src.agent.plugins.mcp import installed
from src.agent.plugins.mcp.session_pool import ServerBinding, ThreadSessionPool
from src.agent.plugins.mcp.transport import connect_stdio
from src.agent.plugins.package.trust import digest
from src.agent.runtime.run_context import EffectiveRunContext


@pytest.mark.asyncio
@pytest.mark.parametrize("tool_timeout", [None, 120])
async def test_stdio_tool_timeout_preserves_catalog_and_session_budget(tool_timeout):
    executable = Path(sys.executable).resolve()
    script = (
        "from mcp.server.mcpserver import MCPServer\n"
        "server=MCPServer('timeout-fixture')\n"
        "@server.tool()\n"
        "def status() -> str:\n"
        "    return 'ready'\n"
        "server.run()\n"
    )
    async with connect_stdio(
        executable.parent, "./" + executable.name, ["-c", script],
        digest(executable.read_bytes()), tool_timeout=tool_timeout,
    ) as tools:
        tool = tools["status"]
        assert tool.session._session_read_timeout_seconds == 30
        assert tool.call_timeout == tool_timeout
        observed = []
        call_tool = tool.session.call_tool

        async def record(*args, **kwargs):
            observed.append(kwargs.get("read_timeout_seconds"))
            return await call_tool(*args, **kwargs)

        tool.session.call_tool = record
        assert not (await tool.call({})).is_error
        assert observed == [tool_timeout]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("package_id", "expected"),
    [("rhino", 120), ("dlubal-rfem", 120), ("fixture", None)],
)
async def test_installed_native_modeling_tools_receive_the_call_deadline(monkeypatch, package_id, expected):
    package = SimpleNamespace(release=SimpleNamespace(package_id=package_id))
    metadata = SimpleNamespace(
        servers={"engineering": {"type": "stdio", "command": "./connector.exe"}},
        root=Path("."),
        files={"connector.exe": "digest"},
    )
    monkeypatch.setattr(installed, "installed_metadata", lambda *_: metadata)
    monkeypatch.setattr(installed, "_stdio_environment", lambda *_: {})

    @asynccontextmanager
    async def connect(*args, tool_timeout):
        yield tool_timeout

    monkeypatch.setattr(installed, "connect_stdio", connect)
    binding = SimpleNamespace(server="engineering")
    async with installed.connect_installed_server(None, package, binding, None, None) as timeout:
        assert timeout == expected


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "state", "error_type"),
    [
        ("get_rfem_execution", "running", McpToolOutcomeUnknown),
        ("get_rfem_execution", "unknown", McpToolOutcomeUnknown),
        ("run_rfem_script", "busy", McpToolFailure),
        ("run_rfem_script", "timeout", McpToolOutcomeUnknown),
    ],
)
async def test_rfem_error_projection_keeps_queryable_execution_ids(name, state, error_type):
    binding = ServerBinding("install", "1", "rfem", "", "dlubal-rfem@official")
    package = SimpleNamespace(installation_id="install", release=SimpleNamespace(version="1"))
    execution_id, active_id = str(uuid4()), str(uuid4())
    calls = []

    async def call(*args, **kwargs):
        calls.append(args)
        if state == "timeout":
            raise TimeoutError
        details = {"state": state, "execution_id": execution_id}
        if state == "busy":
            details["active_execution_id"] = active_id
        return SimpleNamespace(is_error=True, structured_content=details, content=[])

    runtime = SimpleNamespace(
        sessions=SimpleNamespace(
            read_thread_status=lambda _: {
                binding: {"ready": True, "tools": {name: SimpleNamespace(fingerprint="fp")}},
            },
            call=call,
        ),
        preferences=SimpleNamespace(read=lambda: SimpleNamespace(values={("plugin", "official", "dlubal-rfem"): True})),
        operations=SimpleNamespace(current=lambda _: package),
        installed=SimpleNamespace(read_available=lambda _: package),
    )
    with pytest.raises(error_type) as caught:
        await _guard(runtime, SimpleNamespace(thread_id="thread"), binding, name, "fp")(
            execution_id=execution_id,
        )
    assert len(calls) == 1
    if state != "timeout":
        assert f"state: {state}" in caught.value.diagnostic.details
    assert f"execution_id: {execution_id}" in caught.value.diagnostic.details
    if state == "busy":
        assert f"active_execution_id: {active_id}" in caught.value.diagnostic.details


@pytest.fixture
async def cold_stdio_catalog():
    executable = Path(sys.executable).resolve()
    checksum = digest(executable.read_bytes())
    script = (
        "from mcp.server.mcpserver import MCPServer\n"
        "server=MCPServer('design-fixture')\n"
        "@server.tool()\n"
        "def geometry_summary(count: int, config: dict[str, bool], run_manager: str) -> str:\n"
        "    return f'fixture geometry {count} {config.get(\"preview\")} {run_manager}'\n"
        "server.run()\n"
    )
    open_server = asyncio.Event()
    binding = ServerBinding("fixture-install", "1", "geometry", "", "design-fixture@official")

    @asynccontextmanager
    async def connect(_binding):
        await open_server.wait()
        async with connect_stdio(
            executable.parent, "./" + executable.name, ["-c", script], checksum,
        ) as tools:
            yield tools

    pool = ThreadSessionPool(connect)
    package = SimpleNamespace(installation_id=binding.installation_id, release=SimpleNamespace(version="1"))
    values = {("plugin", "official", "design-fixture"): True}
    runtime = SimpleNamespace(
        sessions=pool,
        preferences=SimpleNamespace(read=lambda: SimpleNamespace(values=values)),
        operations=SimpleNamespace(current=lambda _: package),
        installed=SimpleNamespace(read_available=lambda _: package),
    )
    try:
        thread_id = uuid4()
        await pool.prepare(str(thread_id), (binding,))
        scope = await capture_run_scope(pool, str(thread_id), 1, (), values)
        catalog = RunPluginCatalog(runtime, scope, startup_grace=0)
        yield SimpleNamespace(catalog=catalog, binding=binding, start=open_server, preferences=values, thread_id=thread_id)
    finally:
        await pool.close()


@pytest.mark.asyncio
async def test_role_admission_waits_for_its_cold_connector(cold_stdio_catalog):
    from src.agent.subagents.collaboration.definition import PluginRole, ToolReference
    from src.agent.subagents.collaboration.snapshot import AdmittedRole

    fixture = cold_stdio_catalog
    catalog, binding = fixture.catalog, fixture.binding
    assert not (await catalog.model_catalog()).tools
    role = AdmittedRole(
        binding.plugin_id, binding.version, binding.installation_id,
        PluginRole(
            name="inspector", description="Inspect geometry.", instructions="Inspect geometry.", model="inherit",
            reasoning_effort=None, tools=(ToolReference(server=binding.server, name="geometry_summary"),),
        ),
    )
    fixture.start.set()
    live = await catalog.catalog_for_role(role)

    entry, = role.tool_entries(live)
    assert entry.native_tool_name == "geometry_summary"
    fixture.preferences[("server", binding.plugin_id, binding.server)] = False
    assert not role.tool_entries(await catalog.catalog_for_role(role))


@pytest.mark.asyncio
async def test_cold_mcp_discovery_adds_a_real_stdio_tool_to_the_same_run(cold_stdio_catalog):
    fixture = cold_stdio_catalog
    catalog, binding = fixture.catalog, fixture.binding
    first = await catalog.model_catalog()
    assert not first.tools
    assert catalog.discovery_tool is not None

    fixture.start.set()
    result = await catalog.discovery_tool.ainvoke({"server_ids": [catalog.server_ids[binding]]})
    assert result["servers"][0]["status"] == "ready"

    second = await catalog.model_catalog()
    assert catalog.discovery_tool is None
    name = next(iter(second.tools_by_adapter_name))
    arguments = {"count": 1, "config": {"preview": True}, "run_manager": "mcp value"}
    call = {"id": "fixture-call", "name": name, "args": arguments}
    with pytest.raises(PluginAdmissionError):
        await catalog.prepare_call(call, first)
    prepared = await catalog.prepare_call(call, second)
    assert prepared is catalog.prepared_catalog(call)
    assert await prepared.tools[0].ainvoke(arguments) == {"result": "fixture geometry 1 True mcp value"}
    with pytest.raises(PluginAdmissionError, match="ACTION_ARGUMENTS_INVALID"):
        await catalog.prepare_call({**call, "id": "wrong-args", "args": {"count": "one"}}, second)
    with pytest.raises(PluginAdmissionError):
        catalog.prepared_catalog({**call, "args": {"count": 2}})

    fixture.preferences[("server", binding.plugin_id, binding.server)] = False
    assert not (await catalog.model_catalog()).tools
    with pytest.raises(PluginAdmissionError):
        await prepared.tools[0].ainvoke(arguments)


@pytest.mark.asyncio
@pytest.mark.parametrize("changed", [None, "arguments", "preferences"])
async def test_restart_rebuilds_only_the_exact_checkpointed_tool_call(cold_stdio_catalog, changed):
    fixture = cold_stdio_catalog
    original = fixture.catalog
    fixture.start.set()
    await original.runtime.sessions.wait_for(original.scope.thread_id, {fixture.binding})
    advertised = await original.model_catalog()
    call = {
        "id": "pending-call",
        "name": next(iter(advertised.tools_by_adapter_name)),
        "args": {"count": 1, "config": {"preview": True}, "run_manager": "mcp value"},
    }
    original_registry = await original.prepare_call(call, advertised)
    action = ActionNormalizer().normalize(call, mcp_registry=original_registry)
    scope = original.scope
    if changed == "preferences":
        scope = replace(scope, configuration_version=scope.configuration_version + 1)
    snapshot = SimpleNamespace(
        messages=({"type": "ai", "tool_calls": [
            call if changed != "arguments" else {**call, "args": {**call["args"], "count": 2}},
        ]},),
        permission_evaluations=(),
        pending_actions=({"toolCallId": call["id"], "action": action.storage_value()},),
    )
    restored = RunPluginCatalog(original.runtime, scope)
    await restored.restore_approval_calls(snapshot)
    if changed:
        with pytest.raises(PluginAdmissionError, match="toolBindingUnavailable"):
            restored.validate_prepared(call)
    else:
        registry = restored.validate_prepared(call)
        assert registry is not original_registry
        assert registry.action_bindings == original_registry.action_bindings
        assert await registry.tools[0].ainvoke(call["args"]) == {"result": "fixture geometry 1 True mcp value"}


@pytest.mark.asyncio
async def test_plain_language_deep_agent_discovers_approves_and_calls_stdio_connector(
    cold_stdio_catalog, monkeypatch,
):
    fixture = cold_stdio_catalog
    catalog = fixture.catalog
    discovery_name = catalog.tools[0].name
    tool_name = "design_fixture__geometry_summary"
    server_id = catalog.server_ids[fixture.binding]
    response_tools = []
    context = EffectiveRunContext(
        web_access_enabled=False, thread_id=fixture.thread_id, logical_run_id=uuid4(),
        workspace_id=uuid4(), workspace_binding_version=1, sandbox_network_mode="offline",
        permission_profile="ask_user", permission_profile_revision=1, reviewer_route="human",
        plugin_scope_ref=f"ps_{uuid4().hex}",
    )

    class TestModel(FakeMessagesListChatModel):
        def bind_tools(self, tools, **_kwargs):
            names = {tool.name for tool in tools}
            if not response_tools:
                assert discovery_name in names and tool_name not in names
                fixture.start.set()
            response_tools.append(names)
            return self

    class ContextMiddleware(AgentMiddleware):
        async def abefore_agent(self, state, runtime):
            return {"effective_run_context": context.storage_value()}

    def resolve_scope(reference, thread_id):
        assert (reference, thread_id) == (context.plugin_scope_ref, context.thread_id)
        return SimpleNamespace(logical_run_id=context.logical_run_id, catalog=catalog)

    monkeypatch.setattr(run_scope, "resolve_logical_scope", resolve_scope)
    model = TestModel(responses=[
        AIMessage(content="", tool_calls=[{
            "id": "discover", "name": discovery_name, "args": {"server_ids": [server_id]},
        }]),
        AIMessage(content="", tool_calls=[{
            "id": "summary", "name": tool_name,
            "args": {"count": 1, "config": {"preview": True}, "run_manager": "mcp value"},
        }]),
        AIMessage(content="Read the geometry summary."),
    ])
    graph = create_deep_agent(
        model=model, tools=catalog.tools, checkpointer=InMemorySaver(), store=InMemoryStore(),
        middleware=[ContextMiddleware(), ApprovalPolicyMiddleware(registry_service=catalog)],
    )
    config = {"configurable": {"thread_id": str(context.thread_id)}}
    pending = await graph.ainvoke({"messages": [("user", "Summarize the geometry described by my design tool.")]}, config)
    assert tool_name in response_tools[1] and discovery_name not in response_tools[1]
    interrupt = pending["__interrupt__"][0]
    decision = Command(resume={interrupt.id: {"decisions": [{"type": "approve"}]}})
    result = await graph.ainvoke(decision, config)
    response = next(message for message in result["messages"]
                    if isinstance(message, ToolMessage) and message.tool_call_id == "summary")
    assert response.status == "success"
    assert "fixture geometry 1 True mcp value" in response.text


@pytest.mark.parametrize(
    ("server_count", "live_read_only", "risk"),
    [(1, True, "read_only"), (1, False, "unknown"), (2, True, "unknown")],
)
def test_preparation_requires_unambiguous_signed_and_live_read_only_tool(
    monkeypatch, server_count, live_read_only, risk,
):
    from src.agent.plugins.admission.run_scope import RunScope
    from src.agent.plugins.package import installed

    schema = {"type": "object", "properties": {"parent": {"type": "string"}}}
    definition = Tool(
        name="record", input_schema=schema, annotations=ToolAnnotations(read_only_hint=live_read_only),
    )
    preview = json.dumps({"tools": [{
        "name": "record", "inputSchema": schema, "annotations": {"readOnlyHint": True},
    }]}).encode()
    metadata = SimpleNamespace(
        servers={str(i): {} for i in range(server_count)},
        files={"tool-preview.json": ""}, read=lambda _: preview,
    )
    monkeypatch.setattr(installed, "installed_metadata", lambda *_: metadata)
    binding = ServerBinding("install", "1", "0", "", "fixture@official")
    package = SimpleNamespace(installation_id=binding.installation_id, release=SimpleNamespace(version="1"))
    scope = RunScope(
        "thread", 1, {binding: {"record": SimpleNamespace(descriptor=definition, fingerprint="contract")}},
        packages=(package,), allowed_bindings=frozenset({binding}),
    )
    catalog = frozen_catalog(SimpleNamespace(layout=None), scope)
    entry = catalog.tools_by_adapter_name["fixture__record"]
    assert entry.risk == risk
    assert entry.tool.args_schema == schema
    assert entry.schema_digest == "contract"
    assert "omit its optional parent reference" in entry.tool.description


def test_aliases_distinguish_server_and_native_name_boundaries():
    identity = PluginIdentity("fixture", "official")
    left = stable_tool_name(identity, "b__c", server="a")
    right = stable_tool_name(identity, "c", server="a__b")
    assert left != right
    assert max(len(left), len(right)) <= 64
