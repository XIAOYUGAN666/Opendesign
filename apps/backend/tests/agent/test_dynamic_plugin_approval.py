from copy import deepcopy
from types import SimpleNamespace
from uuid import uuid4

import pytest
from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from langgraph.types import Command
from mcp.shared.exceptions import MCPError
from mcp.types import CallToolResult, TextContent

from src.agent.approvals.interrupts import ApprovalInterruptPayload
from src.agent.approvals.middleware import ApprovalPolicyMiddleware
from src.agent.approvals.types import ToolIdentity
from src.agent.plugins import run_scope
from src.agent.plugins.admission import tools as mcp_tools
from src.agent.plugins.catalog import PluginIdentity, PluginToolCatalog, PluginToolEntry
from src.agent.plugins.errors import PluginAdmissionError
from src.agent.runtime.run_context import EffectiveRunContext
from src.agent.subagents.collaboration.tasks import assignment_with_latest_user_text
from src.interfaces.langgraph.approval_resume import _end_group


class _Registry:
    tools_by_adapter_name = {}
    discovery_tool = None

    def __init__(self, advertised, live):
        self.advertised = advertised
        self.live = live
        self.calls = {}
        self.changed = False

    async def model_catalog(self):
        return self.advertised

    async def get_registry_for_runtime(self, _runtime):
        return PluginToolCatalog()

    async def refresh_registry_for_runtime(self, _runtime):
        return PluginToolCatalog()

    async def prepare_call(self, call, advertised):
        assert advertised is self.advertised
        assert call["name"] in advertised.tools_by_adapter_name
        self.calls[call["id"]] = call
        return self.live

    def prepared_catalog(self, call):
        if self.calls.get(call.get("id")) != call:
            raise PluginAdmissionError("toolBindingUnavailable")
        return self.live

    def validate_prepared(self, call):
        if self.changed:
            raise PluginAdmissionError("toolBindingUnavailable")
        return self.prepared_catalog(call)


@pytest.mark.asyncio
@pytest.mark.parametrize("forwarded", [False, True])
async def test_named_user_tool_input_is_bound_before_approval(monkeypatch, forwarded):
    effects = []

    @tool("fixture__record")
    async def live(text: str) -> str:
        """Record the literal user data."""
        effects.append(text)
        return "recorded"

    catalog = _catalog(live, "write", "prompt")
    registry = _Registry(catalog, catalog)
    data = "  甲  \r\n" + "β row\r\n" * 2048
    original = HumanMessage(f"Use the user data.\n```text tool-input:rows\r\n{data}```")
    if forwarded:
        message, length = assignment_with_latest_user_text([original], "Record the rows.")
        original = HumanMessage(message, additional_kwargs={"collaboration_mail": {
            "kind": "dispatch", "user_reference_length": length,
        }})
    call = {"id": "input", "name": live.name, "args": {"text": "{{tool-input:rows}}"}}
    graph, config, _ = _graph(monkeypatch, registry, [
        AIMessage(content=[{
            "type": "function_call", "call_id": "input", "name": live.name,
            "arguments": '{"text":"{{tool-input:rows}}"}',
        }], tool_calls=[call]),
        AIMessage(content="done"),
    ])

    pending = await graph.ainvoke({"messages": [original]}, config)
    approved = pending["__interrupt__"][0]
    assert registry.calls["input"]["args"] == {"text": data}
    assert pending["messages"][-1].tool_calls[0]["args"] == {"text": data}
    assert effects == []
    await graph.ainvoke(Command(resume={approved.id: {"decisions": [{"type": "approve"}]}}), config)
    assert effects == [data]


@pytest.mark.asyncio
@pytest.mark.parametrize("source", [
    "no marked block",
    "```tool-input:rows\nfirst\n```\n```tool-input:rows\nsecond\n```",
])
async def test_unresolved_named_input_never_reaches_mcp_admission(monkeypatch, source):
    @tool("fixture__record")
    async def live(text: str) -> str:
        """Record the literal user data."""
        pytest.fail("unresolved reference reached the tool")

    catalog = _catalog(live, "write", "auto")
    registry = _Registry(catalog, catalog)
    graph, config, _ = _graph(monkeypatch, registry, [
        AIMessage(content="", tool_calls=[
            {"id": "input", "name": live.name, "args": {"text": "{{tool-input:rows}}"}},
        ]),
        AIMessage(content="done"),
    ])
    final = await graph.ainvoke({"messages": [HumanMessage(source)]}, config)
    assert registry.calls == {}
    assert next(msg for msg in final["messages"] if isinstance(msg, ToolMessage)).content == "ACTION_ARGUMENTS_INVALID"


def _catalog(tool, risk, approval_preference):
    entry = PluginToolEntry(
        identity=ToolIdentity("connector", "record"),
        adapter_tool_name=tool.name,
        native_tool_name="record",
        connector_instance_id="connector",
        generation=1,
        schema_digest="contract",
        tool=tool,
        metadata={},
        risk=risk,
        annotation_revision="annotations",
        approval_preference=approval_preference,
        plugin_identity=PluginIdentity(packageId="fixture", sourceIdentity="official"),
    )
    return PluginToolCatalog({tool.name: entry})


def _graph(monkeypatch, registry, scripted, *, tools=()):
    binds = []
    run = EffectiveRunContext(
        web_access_enabled=False,
        thread_id=uuid4(),
        logical_run_id=uuid4(),
        workspace_id=uuid4(),
        workspace_binding_version=1,
        sandbox_network_mode="online",
        permission_profile="full_access",
        permission_profile_revision=1,
        reviewer_route="none",
        plugin_scope_ref=f"ps_{uuid4().hex}",
    )

    class Model(FakeMessagesListChatModel):
        def bind_tools(self, tools, **kwargs):
            binds.append([tool.name for tool in tools])
            return self

    class Context(AgentMiddleware):
        async def abefore_agent(self, state, runtime):
            return {"effective_run_context": run.storage_value()}

    def resolve_scope(reference, thread_id):
        assert reference == run.plugin_scope_ref
        assert thread_id == run.thread_id
        return SimpleNamespace(logical_run_id=run.logical_run_id, catalog=registry)

    monkeypatch.setattr(run_scope, "resolve_logical_scope", resolve_scope)
    graph = create_agent(
        Model(responses=scripted),
        tools=tools,
        middleware=[Context(), ApprovalPolicyMiddleware(registry_service=registry)],
        checkpointer=InMemorySaver(),
        store=InMemoryStore(),
    )
    return graph, {"configurable": {"thread_id": str(run.thread_id)}}, binds


def _snapshot(pending, payload):
    effective = EffectiveRunContext.model_validate(pending["effective_run_context"])
    return SimpleNamespace(
        thread_id=effective.thread_id,
        effective_run_context=effective,
        messages=[message.model_dump(mode="json") for message in pending["messages"]],
        interrupts=[SimpleNamespace(payload=payload)],
        pending_actions=pending["pending_permission_actions"],
        permission_evaluations=pending["permission_evaluations"],
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", [None, "transport", "receipt"])
async def test_mcp_diagnostic_reaches_graph_without_changing_settlement(monkeypatch, fault):
    from src.agent.approvals.gate import ATTEMPT_NAMESPACE, ExecutionAttemptRepository, ExecutionGateError

    if fault == "receipt":
        async def fail_receipt(*args, **kwargs):
            raise ExecutionGateError("EXECUTION_ATTEMPT_UNAVAILABLE")

        monkeypatch.setattr(ExecutionAttemptRepository, "complete", fail_receipt)

    class Binding:
        plugin_id = "fixture@official"
        server = "fixture"

    binding = Binding()
    current = SimpleNamespace(fingerprint="digest")
    message_text = "Original reason\nSecond line"

    async def mcp_call(*args, **kwargs):
        if fault == "transport":
            raise MCPError(-32001, message_text)
        return CallToolResult(isError=True, content=[TextContent(type="text", text=message_text)])

    sessions = SimpleNamespace(
        read_thread_status=lambda _: {binding: {"ready": True, "tools": {"record": current}}},
        call=mcp_call,
    )
    runtime = SimpleNamespace(sessions=sessions, preferences=SimpleNamespace(
        read=lambda: SimpleNamespace(values={}),
    ))
    monkeypatch.setattr(mcp_tools, "binding_is_current", lambda *_: True)
    live = mcp_tools._McpTool.from_function(
        coroutine=mcp_tools._guard(runtime, SimpleNamespace(thread_id="stub"), binding, "record", "digest"),
        name="fixture__record",
        description="Fixture MCP tool",
        args_schema={"type": "object", "properties": {}},
    )
    catalog = _catalog(live, "write", "auto")
    registry = _Registry(catalog, catalog)
    call = {"id": "call_fixture", "name": live.name, "args": {}}
    graph, config, _ = _graph(monkeypatch, registry, [
        AIMessage(content="", tool_calls=[call]), AIMessage(content="done"),
    ])
    final = await graph.ainvoke({"messages": [("user", "record a value")]}, config)
    result = next(message for message in final["messages"] if isinstance(message, ToolMessage))
    assert result.tool_call_id == call["id"] and result.status == "error"
    assert result.content == ("EXECUTION_RESULT_UNKNOWN" if fault else "mcpToolFailed")
    assert result.artifact["details"][-1] == message_text
    assert result.artifact["outcome"] == ("unknown" if fault else "failed")
    attempts = await graph.store.asearch(ATTEMPT_NAMESPACE + (config["configurable"]["thread_id"],))
    assert len(attempts) == 1
    assert attempts[0].value["state"] == ("unknown" if fault else "completed")


@pytest.mark.asyncio
async def test_command_nonzero_exit_displays_the_original_output(monkeypatch):
    @tool
    async def execute(command: str) -> ToolMessage:
        """Simulate the sandbox execute response."""
        return ToolMessage(
            content="First line\nSecond line",
            artifact={"exit_code": 7},
            tool_call_id="command_call",
            name="execute",
        )

    catalog = PluginToolCatalog()
    call = {"id": "command_call", "name": "execute", "args": {"command": "false"}}
    graph, config, _ = _graph(monkeypatch, _Registry(catalog, catalog), [
        AIMessage(content="", tool_calls=[call]), AIMessage(content="done"),
    ], tools=[execute])
    final = await graph.ainvoke({"messages": [("user", "check the command")]}, config)
    result = next(message for message in final["messages"] if isinstance(message, ToolMessage))
    assert result.status == "error"
    assert result.artifact["details"] == ["exit_code: 7", "First line\nSecond line"]


@pytest.mark.asyncio
@pytest.mark.parametrize("changed", [False, True])
async def test_dynamic_tool_approval_uses_live_contract_and_rechecks_before_dispatch(monkeypatch, changed):
    effects = []

    @tool("fixture__record")
    async def cached(text: str) -> str:
        """Cached tool for recording a value."""
        pytest.fail("cached descriptor executed")

    @tool("fixture__record")
    async def live(text: str) -> str:
        """Live tool for recording a value."""
        effects.append(text)
        return "recorded"

    registry = _Registry(_catalog(cached, "read_only", "auto"), _catalog(live, "write", "writes"))
    call = {"id": "call_fixture", "name": live.name, "args": {"text": "fixture input"}}
    graph, config, binds = _graph(monkeypatch, registry, [
        AIMessage(content="", tool_calls=[call]), AIMessage(content="done"),
    ])
    pending = await graph.ainvoke({"messages": [("user", "record a value")]}, config)
    assert binds[:1] == [[live.name]]
    interrupt = pending["__interrupt__"][0]
    payload = ApprovalInterruptPayload.model_validate(interrupt.value)
    assert payload.actions[0].tool_call_id == call["id"]
    assert registry.calls[call["id"]]["args"] == call["args"]
    assert not effects

    registry.changed = changed
    call_ids, identities, completed = _end_group(_snapshot(pending, payload))
    assert call_ids == {call["id"]}
    assert [identity.tool_call_id for identity in identities] == [call["id"]]
    assert not completed

    final = await graph.ainvoke(Command(resume={interrupt.id: {"decisions": [{"type": "approve"}]}}), config)
    result = next(message for message in final["messages"] if isinstance(message, ToolMessage))
    assert effects == ([] if changed else ["fixture input"])
    assert result.content == ("toolBindingUnavailable" if changed else "recorded")


@pytest.mark.asyncio
async def test_end_task_accepts_exact_pre_dispatch_denial_in_a_pending_batch(monkeypatch):
    @tool("fixture__record")
    async def live(text: str) -> str:
        """Live tool awaiting user approval."""
        pytest.fail("tool executed before approval")

    @tool("fixture__unavailable")
    async def unavailable(text: str) -> str:
        """Cached tool with an unavailable live connector."""
        pytest.fail("unprepared tool executed")

    live_catalog = _catalog(live, "write", "prompt")
    unavailable_catalog = _catalog(unavailable, "unknown", "auto")
    advertised = PluginToolCatalog({
        **live_catalog.tools_by_adapter_name, **unavailable_catalog.tools_by_adapter_name,
    })
    registry = _Registry(advertised, live_catalog)
    prepare_live = registry.prepare_call

    async def prepare(call, catalog):
        if call["name"] == unavailable.name:
            raise PluginAdmissionError("mcpStartupTimeout")
        return await prepare_live(call, catalog)

    monkeypatch.setattr(registry, "prepare_call", prepare)
    graph, config, _ = _graph(monkeypatch, registry, [AIMessage(content="", tool_calls=[
        {"id": "pending", "name": live.name, "args": {"text": "pending record"}},
        {"id": "denied", "name": unavailable.name, "args": {"text": "hidden record"}},
    ])])
    pending = await graph.ainvoke({"messages": [("user", "record two values")]}, config)
    payload = ApprovalInterruptPayload.model_validate(pending["__interrupt__"][0].value)
    snapshot = _snapshot(pending, payload)

    call_ids, identities, completed = _end_group(snapshot)
    assert call_ids == {"pending", "denied"}
    assert [identity.tool_call_id for identity in identities] == ["pending"]
    assert not completed

    changed_arguments = deepcopy(snapshot)
    changed_arguments.messages[-1]["tool_calls"][1]["args"]["text"] = "unexpected text"
    with pytest.raises(ValueError, match="missing gate identity"):
        _end_group(changed_arguments)

    duplicate_record = deepcopy(snapshot)
    duplicate_record.permission_evaluations.append(duplicate_record.permission_evaluations[-1])
    with pytest.raises(ValueError, match="missing gate identity"):
        _end_group(duplicate_record)


@pytest.mark.asyncio
async def test_dynamic_tool_never_prepares_an_unadvertised_alias(monkeypatch):
    registry = _Registry(PluginToolCatalog(), PluginToolCatalog())
    graph, config, _ = _graph(monkeypatch, registry, [
        AIMessage(content="", tool_calls=[{"id": "forged", "name": "fixture__record", "args": {}}]),
        AIMessage(content="done"),
    ])
    result = await graph.ainvoke({"messages": [("user", "hello")]}, config)
    assert not registry.calls
    assert not result.get("__interrupt__")
    message = next(message for message in result["messages"] if isinstance(message, ToolMessage))
    assert message.status == "error"


@pytest.mark.asyncio
@pytest.mark.parametrize("visible", [False, True])
async def test_discovery_tool_executes_only_when_advertised(monkeypatch, visible):
    effects = []

    @tool
    async def find_plugin_tools(server_ids: list[str]) -> str:
        """Discover tools from relevant connectors."""
        effects.append(server_ids)
        return "ready"

    registry = _Registry(PluginToolCatalog(), PluginToolCatalog())
    registry.discovery_tool = find_plugin_tools if visible else None
    server_id = "server_0123456789abcdef"
    graph, config, binds = _graph(monkeypatch, registry, [
        AIMessage(content="", tool_calls=[{
            "id": "discover", "name": find_plugin_tools.name, "args": {"server_ids": [server_id]},
        }]),
        AIMessage(content="done"),
    ], tools=[find_plugin_tools])
    final = await graph.ainvoke({"messages": [("user", "find task tools")]}, config)
    assert effects == ([[server_id]] if visible else [])
    assert binds[:1] == ([[find_plugin_tools.name]] if visible else [])
    assert not final.get("__interrupt__")


@pytest.mark.asyncio
async def test_model_receives_safe_readiness_reason_without_untrusted_identifiers(monkeypatch):
    from langchain.agents.middleware import ModelRequest, ModelResponse
    from tests.agent.test_approval_middleware import effective

    catalog = PluginToolCatalog(server_failures=(
        ("fixture@official", "data", "mcpAuthorizationRequired"),
        ("hidden", "bad\nidentifier", "mcpConnectionFailed"),
        ("fixture@official", "private", "raw connection details"),
    ))
    registry = _Registry(catalog, PluginToolCatalog())
    middleware = ApprovalPolicyMiddleware(registry_service=registry)
    monkeypatch.setattr(middleware, "_require_dynamic_scope", lambda _: None)

    async def handle(request):
        assert "previous instruction" in request.system_message.text
        assert "fixture@official / data" in request.system_message.text
        assert "mcpAuthorizationRequired" in request.system_message.text
        assert "hidden" not in request.system_message.text
        assert "raw connection details" not in request.system_message.text
        return ModelResponse(result=[AIMessage(content="done")])

    await middleware.awrap_model_call(ModelRequest(
        model=FakeMessagesListChatModel(responses=[]), messages=[],
        system_message=SystemMessage(content="previous instruction"),
        state={"effective_run_context": effective()},
    ), handle)
