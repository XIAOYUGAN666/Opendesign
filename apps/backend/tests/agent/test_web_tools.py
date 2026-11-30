import json

import pytest

from src.agent.tools.factory import create_tools_param


def test_tool_activity_fixture_uses_the_current_web_artifact_contract():
    from src.agent.tools.schemas import WebReadArtifactV1
    from tests.fixtures.tool_activity_cases import tool_ui_calls, tool_ui_results

    calls = tool_ui_calls()
    messages = tool_ui_results(None)
    assert [message.tool_call_id for message in messages] == [call["id"] for call in calls]
    web = WebReadArtifactV1.model_validate_json(json.dumps(messages[7].artifact))
    assert web.result.operation == "search"
    assert web.result.results[0].url == "https://www.assistant-ui.com/docs/tools/tool-ui"


def test_new_tools_are_always_registered():
    tools = create_tools_param()
    assert {item.name for item in tools} == {"web_search", "web_fetch"}
    assert all(item.coroutine is not None for item in tools)


@pytest.mark.asyncio
async def test_async_tools_require_gate_and_preserve_artifact():
    tools = {item.name: item for item in create_tools_param()}
    with pytest.raises((RuntimeError, NotImplementedError, ValueError)):
        tools["web_search"].invoke({"query": "official docs"})
    with pytest.raises((RuntimeError, NotImplementedError, ValueError)):
        tools["web_search"].invoke({"type": "tool_call", "name": "web_search", "id": "1", "args": {"query": "official docs"}})
    with pytest.raises(RuntimeError):
        await tools["web_search"].ainvoke({"type": "tool_call", "name": "web_search", "id": "1", "args": {"query": "official docs"}})

@pytest.mark.asyncio
@pytest.mark.parametrize("name,args,payload", [
    ("web_search", {"query": "official docs"}, {"results": [{
        "title": "Official", "url": "https://example.com/docs", "summary": "Evidence",
        "snippet": "Short excerpt", "site_name": "Example Docs",
        "rerank_score": 2.4, "authority": 3, "date": None, "content": "",
        "site_icon": "https://example.com/favicon.ico",
    }]}),
    ("web_fetch", {"url": "https://example.com/docs"}, {"title": "Official", "content": "Evidence body"}),
])
async def test_real_tools_in_official_graph_claim_before_http(monkeypatch, name, args, payload):
    import httpx
    from langchain_core.messages import AIMessage
    from langgraph.graph import StateGraph, START, END
    from langgraph.prebuilt import ToolNode
    from langgraph.store.memory import InMemoryStore
    from src.agent.approvals.middleware import ApprovalPolicyMiddleware
    from src.agent.approvals.state import ApprovalMiddlewareState
    from src.agent.tools import client as client_module
    from tests.agent.test_web_approval import call, configured, effective, evaluate

    monkeypatch.setenv("DEEPSEEK_SEARCH_API_KEY", "synthetic-test-key")
    calls = []
    store = InMemoryStore()
    async def transport(request):
        # Every legitimate provider call follows durable admission.
        assert store._data
        assert request.url == f"https://api.deepseek.com/v1/tools/{'search' if name == 'web_search' else 'fetch'}"
        assert request.headers["authorization"] == "Bearer synthetic-test-key"
        calls.append(request)
        return httpx.Response(200, json=payload)
    monkeypatch.setattr(client_module, "_new_web_http_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(transport), trust_env=False, follow_redirects=False))
    middleware = ApprovalPolicyMiddleware(tool_environment=configured())
    tool_call = call(name, args)
    state = await evaluate(middleware, tool_call, effective("full_access"))
    state["messages"].append(AIMessage(content="", tool_calls=[tool_call]))
    graph = StateGraph(ApprovalMiddlewareState)
    graph.add_node("tools", ToolNode(create_tools_param(), awrap_tool_call=middleware.awrap_tool_call))
    graph.add_edge(START, "tools")
    graph.add_edge("tools", END)
    graph = graph.compile(store=store)
    output = await graph.ainvoke(state)
    message = output["messages"][-1]
    assert message.status == "success"
    assert message.artifact["kind"] == "web-read"
    assert message.artifact["result"]["operation"] == ("search" if name == "web_search" else "fetch")
    if name == "web_search":
        source = message.artifact["result"]["results"][0]
        assert source["summary"] == "Evidence"
        assert source["snippet"] == "Short excerpt"
        assert source["site_name"] == "Example Docs"
        assert source["site_icon"] == "https://example.com/favicon.ico"
    assert len(calls) == 1
    replay = await graph.ainvoke(state)
    assert replay["messages"][-1].status == "error" and len(calls) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("outcome,category,state", [("known", "rate_limited", "completed"), ("unknown", "timeout", "unknown")])
async def test_real_wrapper_preserves_error_and_gate_fact(monkeypatch, outcome, category, state):
    from contextlib import asynccontextmanager
    from types import SimpleNamespace
    from src.agent.approvals.middleware import ApprovalPolicyMiddleware
    from src.agent.tools import web
    from src.agent.tools.client import WebToolError
    from tests.agent.test_web_dispatch import Store
    from tests.agent.test_web_approval import call, configured, effective, evaluate

    class Client:
        async def search(self, request):
            raise WebToolError(category, outcome)
    @asynccontextmanager
    async def borrow():
        yield Client()
    monkeypatch.setattr(web, "borrow_web_client", borrow)
    middleware = ApprovalPolicyMiddleware(tool_environment=configured())
    tool_call = call(args={"query": "official docs"})
    run_state = await evaluate(middleware, tool_call, effective("full_access"))
    store = Store()
    request = SimpleNamespace(state=run_state, tool_call=tool_call, runtime=SimpleNamespace(store=store))
    async def handler(req):
        return await web.web_search.ainvoke({**req.tool_call, "type": "tool_call"})
    result = await middleware.awrap_tool_call(request, handler)
    assert result.status == "error" and category in result.content
    assert ("EXECUTION_RESULT_UNKNOWN" in result.content) == (outcome == "unknown")
    assert next(iter(store.values.values()))["state"] == state

@pytest.mark.asyncio
async def test_web_http_failure_preserves_body_and_status_without_credentials():
    import httpx
    from pydantic import SecretStr
    from src.agent.tools.client import DeepSeekWebClient, WebToolError
    from src.agent.tools.environment import ToolEnvironment
    from src.agent.tools.schemas import WebSearchInput

    async def transport(_request):
        return httpx.Response(429, json={
            "error": {"message": "Rate limited.\nCredential used: synthetic-web-token"},
        })

    environment = ToolEnvironment(deepseek_search_api_key=SecretStr("synthetic-web-token"))
    async with httpx.AsyncClient(transport=httpx.MockTransport(transport)) as http:
        with pytest.raises(WebToolError) as captured:
            await DeepSeekWebClient(http, environment).search(WebSearchInput(query="contract"))
    assert captured.value.outcome == "known"
    assert captured.value.details == ("429", "Rate limited.\nCredential used: [REDACTED]")


@pytest.mark.asyncio
async def test_chat_model_switch_does_not_change_web_credential(monkeypatch):
    import httpx
    from src.agent.models.environment import ModelEnvironment
    from src.agent.models.factory import create_model
    from src.agent.tools import client as client_module
    from src.agent.tools.schemas import WebSearchInput
    from pydantic import SecretStr
    from src.agent.tools.environment import ToolEnvironment

    search_key = "synthetic-shared-key"
    environment = ToolEnvironment(deepseek_search_api_key=SecretStr(search_key))
    used = []
    async def transport(request):
        assert request.headers["authorization"] == "Bearer " + search_key
        used.append(str(request.url))
        return httpx.Response(200, json={"results": []})
    async with httpx.AsyncClient(transport=httpx.MockTransport(transport), trust_env=False) as http:
        client = client_module.DeepSeekWebClient(http, environment)
        for selection in ("deepseek:deepseek-flash", "openai:gpt-6-luna"):
            create_model(selection, ModelEnvironment("synthetic-openai", search_key))
            await client.search(WebSearchInput(query="official docs"))
        # The search works with a different active model and without a DeepSeek model key.
        create_model("openai:gpt-6-luna", ModelEnvironment("synthetic-openai", ""))
        await client.search(WebSearchInput(query="official docs"))
    assert used == ["https://api.deepseek.com/v1/tools/search"] * 3

@pytest.mark.asyncio
async def test_real_wrapper_cancellation_marks_unknown_and_blocks_replay(monkeypatch):
    import asyncio
    from contextlib import asynccontextmanager
    from types import SimpleNamespace
    from src.agent.approvals.middleware import ApprovalPolicyMiddleware
    from src.agent.tools import web
    from tests.agent.test_web_dispatch import Store
    from tests.agent.test_web_approval import call, configured, effective, evaluate
    started = asyncio.Event()
    class Client:
        async def search(self, request):
            started.set()
            await asyncio.Event().wait()
    @asynccontextmanager
    async def borrow():
        yield Client()
    monkeypatch.setattr(web, "borrow_web_client", borrow)
    middleware = ApprovalPolicyMiddleware(tool_environment=configured())
    tool_call = call(args={"query": "official docs"})
    run_state = await evaluate(middleware, tool_call, effective("full_access"))
    store = Store()
    request = SimpleNamespace(state=run_state, tool_call=tool_call, runtime=SimpleNamespace(store=store))
    async def handler(req):
        return await web.web_search.ainvoke({**req.tool_call, "type": "tool_call"})
    task = asyncio.create_task(middleware.awrap_tool_call(request, handler))
    await asyncio.wait_for(started.wait(), 2)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert next(iter(store.values.values()))["state"] == "unknown"
    result = await middleware.awrap_tool_call(request, handler)
    assert result.status == "error" and "EXECUTION_RESULT_UNKNOWN" in result.content


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["copied_context", "id", "name", "args"])
async def test_real_wrapper_rejects_sibling_or_mismatched_invocation(monkeypatch, fault):
    import asyncio
    from contextlib import asynccontextmanager
    from src.agent.approvals.web_dispatch import bind_web_dispatch
    from src.agent.tools import web
    from tests.agent.test_web_dispatch import action_identity
    calls = []
    @asynccontextmanager
    async def borrow():
        calls.append(True)
        raise AssertionError("must not dispatch")
        yield
    monkeypatch.setattr(web, "borrow_web_client", borrow)
    action, identity = action_identity()
    call = {"type": "tool_call", "name": "web_search", "id": "web-1", "args": {"query": "official docs"}}
    if fault == "id":
        call["id"] = "other"
    elif fault == "name":
        call["name"] = "web_fetch"
    elif fault == "args":
        call["args"] = {"query": "different"}
    with bind_web_dispatch(action, identity, enabled=True):
        with pytest.raises((RuntimeError, ValueError)):
            if fault == "copied_context":
                await asyncio.create_task(web.web_search.ainvoke(call))
            else:
                await web.web_search.ainvoke(call)
    assert not calls

@pytest.mark.asyncio
@pytest.mark.parametrize("tool_name", ["web_search", "execute"])
async def test_full_deep_agent_workspace_gate_preserves_order(monkeypatch, tool_name):
    import logging
    import httpx
    from deepagents import create_deep_agent
    from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
    from langchain_core.messages import AIMessage, HumanMessage
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.store.memory import InMemoryStore
    from langgraph.types import Command
    from src.agent.graphs.assembly import assemble_agent_params
    from src.agent.workspace.lazy_backend import WorkspaceRunScope
    from src.agent.workspace.middleware import create_workspace_session_middleware
    from src.agent.models.environment import ModelEnvironment
    from src.agent.tools import client as client_module
    from tests.agent.test_web_approval import effective

    class Model(FakeMessagesListChatModel):
        def bind_tools(self, tools, **kwargs):
            return self
    ensure_calls = []
    async def factory():
        ensure_calls.append(True)
        raise AssertionError("unapproved or web call created E2B")
    scope = WorkspaceRunScope(factory)
    context = effective("full_access" if tool_name == "web_search" else "ask_user")
    scope.effective_run_context = context
    args = {"query": "official docs"} if tool_name == "web_search" else {"command": "echo synthetic"}
    model = Model(responses=[AIMessage(content="", tool_calls=[{"name": tool_name, "id": "main-1", "args": args}]), AIMessage(content="done")])
    provider_calls = []
    async def transport(request):
        provider_calls.append(request)
        return httpx.Response(200, json={"results": []})
    monkeypatch.setenv("DEEPSEEK_SEARCH_API_KEY", "synthetic-test-key")
    monkeypatch.setattr(client_module, "_new_web_http_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(transport), trust_env=False))
    import src.agent.middleware.runtime.model as dynamic
    monkeypatch.setattr(dynamic, "create_model", lambda *args: model)
    params = assemble_agent_params(model_environment=ModelEnvironment("synthetic", "synthetic"), logger=logging.getLogger("test"), backend=scope.backend, workspace_execution=True, workspace_scope=scope, effective_run_context=context, skills_sources=())
    params["model"] = model
    params["middleware"].append(create_workspace_session_middleware(scope, context))
    params["checkpointer"] = InMemorySaver()
    params["store"] = InMemoryStore()
    graph = create_deep_agent(**params)
    config = {"configurable": {"thread_id": str(context.thread_id)}}
    result = await graph.ainvoke({"messages": [HumanMessage(content="synthetic test")]}, config=config)
    if tool_name == "web_search":
        message = next(message for message in result["messages"] if message.type == "tool")
        assert message.status == "success" and message.artifact["kind"] == "web-read"
    else:
        assert result.get("__interrupt__")
        result = await graph.ainvoke(Command(resume={"decisions": [{"type": "reject"}]}), config=config)
        assert any(message.type == "tool" and "reject" in str(message.content).lower() for message in result["messages"])
    assert len(provider_calls) == (1 if tool_name == "web_search" else 0)
    assert ensure_calls == [] and not scope.started

@pytest.mark.asyncio
async def test_private_handoff_is_single_use_and_expires(monkeypatch):
    import asyncio
    import httpx
    from src.agent.approvals.web_dispatch import bind_web_dispatch, handoff_web_dispatch_tool
    from src.agent.tools import client as client_module, web
    from tests.agent.test_web_dispatch import action_identity
    calls = []
    async def transport(request):
        calls.append(True)
        return httpx.Response(200, json={"results": []})
    monkeypatch.setenv("DEEPSEEK_SEARCH_API_KEY", "synthetic-test-key")
    monkeypatch.setattr(client_module, "_new_web_http_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(transport), trust_env=False))
    action, identity = action_identity()
    envelope = {"type": "tool_call", "name": "web_search", "id": "web-1", "args": {"query": "official docs"}}
    with bind_web_dispatch(action, identity, enabled=True):
        private = handoff_web_dispatch_tool(web.web_search)
        with pytest.raises(RuntimeError):
            handoff_web_dispatch_tool(web.web_search)
        with pytest.raises(RuntimeError):
            await asyncio.create_task(web.web_search.ainvoke(envelope))
        result = await asyncio.create_task(private.ainvoke(envelope))
        assert result.status == "success"
        with pytest.raises(RuntimeError):
            await private.ainvoke(envelope)
    with pytest.raises(RuntimeError):
        await private.ainvoke(envelope)
    assert calls == [True]


@pytest.mark.asyncio
async def test_private_handoff_abandoned_cannot_execute_after_scope(monkeypatch):
    from src.agent.approvals.web_dispatch import bind_web_dispatch, handoff_web_dispatch_tool
    from src.agent.tools import web
    from tests.agent.test_web_dispatch import action_identity
    action, identity = action_identity()
    with bind_web_dispatch(action, identity, enabled=True):
        private = handoff_web_dispatch_tool(web.web_search)
    with pytest.raises(RuntimeError):
        await private.ainvoke({"type": "tool_call", "name": "web_search", "id": "web-1", "args": {"query": "official docs"}})

@pytest.mark.parametrize("search_configured", [True, False])
def test_production_graph_starts_openai_only_without_deepseek_key(monkeypatch, search_configured):
    from src.agent.graphs.composition import build_agent_graph
    from src.agent.models.environment import load_model_environment
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-openai")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    if search_configured:
        monkeypatch.setenv("DEEPSEEK_SEARCH_API_KEY", "synthetic-search")
    else:
        monkeypatch.delenv("DEEPSEEK_SEARCH_API_KEY", raising=False)
    environment = load_model_environment()
    assert environment.openai_api_key == "synthetic-openai"
    assert environment.deepseek_api_key == ""
    assert build_agent_graph() is not None


@pytest.mark.asyncio
async def test_missing_reviewer_key_only_fails_auto_route(monkeypatch):
    from src.agent.approvals.middleware import ApprovalPolicyMiddleware
    from src.agent.models.environment import ModelEnvironment
    from tests.agent.test_web_approval import call, configured, effective, evaluate
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setenv("DEEPSEEK_SEARCH_API_KEY", "synthetic-search")
    middleware = ApprovalPolicyMiddleware(model_environment=ModelEnvironment("synthetic-openai", ""), tool_environment=configured())
    for profile in ("ask_user", "full_access", "auto_review"):
        state = await evaluate(middleware, call(args={"query": "official docs"}), effective(profile))
        evaluations = state.get("permission_evaluations", [])
        assert evaluations
        if profile == "auto_review":
            assert evaluations[0]["route"] == "deny"
            assert evaluations[0]["reasonCode"] == "AUTOMATIC_REVIEW_FAILED"
            assert not state.get("pending_permission_actions")
            assert not state.get("execution_permits")
        elif profile == "ask_user":
            assert state.get("pending_permission_actions")
        else:
            assert state.get("execution_permits")

@pytest.mark.asyncio
@pytest.mark.parametrize("fault,category,expected_state", [
    ("known", "rate_limited", "completed"),
    ("not_dispatched", "upstream_unavailable", "completed"),
    ("unknown", "timeout", "unknown"),
    ("cancel", None, "unknown"),
])
async def test_official_private_handoff_faults_invalidate_and_prevent_replay(monkeypatch, fault, category, expected_state):
    import asyncio
    import httpx
    from langchain_core.messages import AIMessage
    from langgraph.graph import StateGraph, START, END
    from langgraph.prebuilt import ToolNode
    from langgraph.store.memory import InMemoryStore
    from src.agent.approvals.middleware import ApprovalPolicyMiddleware
    from src.agent.approvals.state import ApprovalMiddlewareState
    from src.agent.tools import client as client_module
    from src.agent.tools.web import web_search
    from tests.agent.test_web_approval import call, configured, effective, evaluate

    monkeypatch.setenv("DEEPSEEK_SEARCH_API_KEY", "synthetic-test-key")
    started = asyncio.Event()
    calls, clones = [], []
    async def transport(request):
        calls.append(True)
        started.set()
        if fault == "known":
            return httpx.Response(429)
        if fault == "not_dispatched":
            raise httpx.ConnectError("synthetic", request=request)
        if fault == "unknown":
            raise httpx.ReadTimeout("synthetic", request=request)
        await asyncio.Event().wait()
    monkeypatch.setattr(client_module, "_new_web_http_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(transport), trust_env=False))
    middleware = ApprovalPolicyMiddleware(tool_environment=configured())
    tool_call = call(args={"query": "official docs"})
    context = effective("full_access")
    state = await evaluate(middleware, tool_call, context)
    state["messages"].append(AIMessage(content="", tool_calls=[tool_call]))
    store = InMemoryStore()
    async def wrapped(request, handler):
        async def downstream(admitted):
            assert admitted is not request and admitted.tool is not web_search
            clones.append(admitted.tool)
            return await asyncio.create_task(handler(admitted))
        return await middleware.awrap_tool_call(request, downstream)
    graph = StateGraph(ApprovalMiddlewareState)
    graph.add_node("tools", ToolNode(create_tools_param(), awrap_tool_call=wrapped))
    graph.add_edge(START, "tools")
    graph.add_edge("tools", END)
    graph = graph.compile(store=store)
    invocation = asyncio.create_task(graph.ainvoke(state))
    await asyncio.wait_for(started.wait(), 2)
    if fault == "cancel":
        invocation.cancel()
        with pytest.raises(asyncio.CancelledError):
            await invocation
    else:
        result = await invocation
        message = result["messages"][-1]
        assert message.status == "error" and category in message.content
        assert ("EXECUTION_RESULT_UNKNOWN" in message.content) == (fault == "unknown")
    assert len(clones) == 1 and calls == [True]
    facts = await store.asearch(("approval", "execution-attempts", str(context.thread_id)))
    assert len(facts) == 1 and facts[0].value["state"] == expected_state
    if expected_state == "completed":
        assert facts[0].value["resultStatus"] == "tool_error"
    with pytest.raises(RuntimeError):
        await clones[0].ainvoke({**tool_call, "type": "tool_call"})
    replay = await graph.ainvoke(state)
    assert replay["messages"][-1].status == "error"
    assert len(clones) == 1 and calls == [True]

@pytest.mark.asyncio
async def test_openai_only_production_graph_executes_gated_search(monkeypatch):
    import httpx
    from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
    from langchain_core.messages import AIMessage, HumanMessage
    from langgraph.store.memory import InMemoryStore
    from src.agent.graphs.composition import build_agent_graph
    from src.agent.workspace.lazy_backend import WorkspaceRunScope
    from src.agent.runtime.context import AgentRuntimeContext
    from src.agent.tools import client as client_module
    from tests.agent.test_web_approval import effective
    import src.agent.middleware.runtime.model as dynamic

    class Model(FakeMessagesListChatModel):
        def bind_tools(self, tools, **kwargs):
            return self
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-openai")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setenv("DEEPSEEK_SEARCH_API_KEY", "synthetic-search")
    calls = []
    async def transport(request):
        assert request.headers["authorization"] == "Bearer synthetic-search"
        calls.append(str(request.url))
        return httpx.Response(200, json={"results": []})
    monkeypatch.setattr(client_module, "_new_web_http_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(transport), trust_env=False))
    model = Model(responses=[AIMessage(content="", tool_calls=[{"name": "web_search", "id": "main-openai-1", "args": {"query": "official docs"}}]), AIMessage(content="done")])
    selected = []
    def selected_model(model_id, environment):
        selected.append((model_id, bool(environment.openai_api_key), bool(environment.deepseek_api_key)))
        return model
    monkeypatch.setattr(dynamic, "create_model", selected_model)
    async def no_workspace():
        raise AssertionError("web search must not create Workspace")
    scope = WorkspaceRunScope(no_workspace)
    context = effective("full_access")
    scope.effective_run_context = context
    graph = build_agent_graph(backend=scope.backend, workspace_session=scope, effective_run_context=context, skills_sources=())
    graph.store = InMemoryStore()
    output = await graph.ainvoke({"messages": [HumanMessage(content="search official docs")]}, context=AgentRuntimeContext(model="openai:gpt-6-luna"))
    message = next(item for item in output["messages"] if item.type == "tool")
    assert message.status == "success" and message.artifact["kind"] == "web-read"
    assert calls == ["https://api.deepseek.com/v1/tools/search"]
    assert selected and all(item == ("openai:gpt-6-luna", True, False) for item in selected)
    assert not scope.started


@pytest.mark.asyncio
async def test_deepseek_only_production_graph_executes_gated_search(monkeypatch):
    import httpx
    from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
    from langchain_core.messages import AIMessage, HumanMessage
    from langgraph.store.memory import InMemoryStore
    from src.agent.graphs.composition import build_agent_graph
    from src.agent.workspace.lazy_backend import WorkspaceRunScope
    from src.agent.runtime.context import AgentRuntimeContext
    from src.agent.tools import client as client_module
    from tests.agent.test_web_approval import effective
    import src.agent.middleware.runtime.model as dynamic

    class Model(FakeMessagesListChatModel):
        def bind_tools(self, tools, **kwargs):
            return self
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "synthetic-shared-key")
    monkeypatch.setenv("DEEPSEEK_SEARCH_API_KEY", "synthetic-shared-key")
    calls = []
    async def transport(request):
        assert request.headers["authorization"] == "Bearer synthetic-shared-key"
        calls.append(str(request.url))
        return httpx.Response(200, json={"results": []})
    monkeypatch.setattr(client_module, "_new_web_http_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(transport), trust_env=False))
    model = Model(responses=[AIMessage(content="", tool_calls=[{"name": "web_search", "id": "main-deepseek-1", "args": {"query": "official docs"}}]), AIMessage(content="done")])
    selected = []
    def selected_model(model_id, environment):
        selected.append((model_id, bool(environment.openai_api_key), bool(environment.deepseek_api_key)))
        return model
    monkeypatch.setattr(dynamic, "create_model", selected_model)
    async def no_workspace():
        raise AssertionError("web search must not create Workspace")
    scope = WorkspaceRunScope(no_workspace)
    context = effective("full_access")
    scope.effective_run_context = context
    graph = build_agent_graph(backend=scope.backend, workspace_session=scope, effective_run_context=context, skills_sources=())
    graph.store = InMemoryStore()
    output = await graph.ainvoke({"messages": [HumanMessage(content="search official docs")]}, context=AgentRuntimeContext(model="deepseek:deepseek-flash"))
    message = next(item for item in output["messages"] if item.type == "tool")
    assert message.status == "success" and message.artifact["kind"] == "web-read"
    assert calls == ["https://api.deepseek.com/v1/tools/search"]
    assert selected and all(item == ("deepseek:deepseek-flash", False, True) for item in selected)
    assert not scope.started

@pytest.mark.asyncio
async def test_openai_only_ask_graph_interrupts_then_approved_search(monkeypatch):
    import httpx
    from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
    from langchain_core.messages import AIMessage, HumanMessage
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.store.memory import InMemoryStore
    from langgraph.types import Command
    from src.agent.graphs.composition import build_agent_graph
    from src.agent.workspace.lazy_backend import WorkspaceRunScope
    from src.agent.runtime.context import AgentRuntimeContext
    from src.agent.tools import client as client_module
    from tests.agent.test_web_approval import effective
    import src.agent.middleware.runtime.model as dynamic

    class Model(FakeMessagesListChatModel):
        def bind_tools(self, tools, **kwargs):
            return self
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-openai")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setenv("DEEPSEEK_SEARCH_API_KEY", "synthetic-search")
    calls = []
    async def transport(request):
        assert request.headers["authorization"] == "Bearer synthetic-search"
        calls.append(True)
        return httpx.Response(200, json={"results": []})
    monkeypatch.setattr(client_module, "_new_web_http_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(transport), trust_env=False))
    model = Model(responses=[AIMessage(content="", tool_calls=[{"name": "web_search", "id": "ask-1", "args": {"query": "official docs"}}]), AIMessage(content="done")])
    monkeypatch.setattr(dynamic, "create_model", lambda *args: model)
    async def no_workspace():
        raise AssertionError("web search must not create Workspace")
    scope = WorkspaceRunScope(no_workspace)
    effective_context = effective("ask_user")
    scope.effective_run_context = effective_context
    graph = build_agent_graph(backend=scope.backend, workspace_session=scope, effective_run_context=effective_context, skills_sources=())
    graph.store = InMemoryStore()
    graph.checkpointer = InMemorySaver()
    config = {"configurable": {"thread_id": str(effective_context.thread_id)}}
    runtime = AgentRuntimeContext(model="openai:gpt-6-luna")
    first = await graph.ainvoke({"messages": [HumanMessage(content="search official docs")]}, config=config, context=runtime)
    assert first.get("__interrupt__") and calls == [] and not scope.started
    final = await graph.ainvoke(Command(resume={"decisions": [{"type": "approve"}]}), config=config, context=runtime)
    message = next(item for item in final["messages"] if item.type == "tool")
    assert message.status == "success" and message.artifact["kind"] == "web-read"
    assert calls == [True] and not scope.started

@pytest.mark.asyncio
@pytest.mark.parametrize("requested", ["deepseek:deepseek-flash", None])
async def test_missing_selected_deepseek_key_never_invokes_bootstrap_model(monkeypatch, requested):
    from unittest.mock import AsyncMock
    from langchain_core.messages import HumanMessage
    from langchain_openai import ChatOpenAI
    from src.agent.graphs.composition import build_agent_graph
    from src.agent.workspace.lazy_backend import WorkspaceRunScope
    from src.agent.runtime.context import AgentRuntimeContext
    from src.agent.models.deepseek_responses import DeepSeekResponses
    from src.agent.models.environment import MissingModelEnvironmentError
    from tests.agent.test_web_approval import effective

    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-openai")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setenv("DEEPSEEK_SEARCH_API_KEY", "synthetic-search")
    bootstrap_generate, bootstrap_stream = AsyncMock(), AsyncMock()
    deepseek_generate, deepseek_stream = AsyncMock(), AsyncMock()
    monkeypatch.setattr(ChatOpenAI, "_agenerate", bootstrap_generate)
    monkeypatch.setattr(ChatOpenAI, "_astream", bootstrap_stream)
    monkeypatch.setattr(DeepSeekResponses, "_agenerate", deepseek_generate)
    monkeypatch.setattr(DeepSeekResponses, "_astream", deepseek_stream)
    async def no_workspace():
        raise AssertionError("model error must not start Workspace")
    scope = WorkspaceRunScope(no_workspace)
    context = effective("full_access")
    scope.effective_run_context = context
    graph = build_agent_graph(backend=scope.backend, workspace_session=scope, effective_run_context=context, skills_sources=())
    runtime = AgentRuntimeContext(model=requested) if requested else AgentRuntimeContext()
    with pytest.raises(MissingModelEnvironmentError) as error:
        await graph.ainvoke({"messages": [HumanMessage(content="synthetic question")]}, context=runtime)
    assert error.value.missing == ("DEEPSEEK_API_KEY",)
    bootstrap_generate.assert_not_called()
    bootstrap_stream.assert_not_called()
    deepseek_generate.assert_not_called()
    deepseek_stream.assert_not_called()
    assert not scope.started

@pytest.mark.asyncio
async def test_resumed_graph_revalidates_selected_model_before_generation(monkeypatch):
    from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
    from langchain_core.messages import AIMessage, HumanMessage
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.store.memory import InMemoryStore
    from langgraph.types import Command
    from src.agent.graphs.composition import build_agent_graph
    from src.agent.workspace.lazy_backend import WorkspaceRunScope
    from src.agent.runtime.context import AgentRuntimeContext
    from src.agent.models.environment import MissingModelEnvironmentError
    from src.agent.models.factory import create_model
    from tests.agent.test_web_approval import effective
    import src.agent.middleware.runtime.model as dynamic

    class Model(FakeMessagesListChatModel):
        def bind_tools(self, tools, **kwargs):
            return self
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-openai")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    model = Model(responses=[AIMessage(content="", tool_calls=[{"name": "execute", "id": "resume-1", "args": {"command": "echo synthetic"}}]), AIMessage(content="must not execute")])
    def selected_model(model_id, environment):
        return model if model_id == "openai:gpt-6-luna" else create_model(model_id, environment)
    monkeypatch.setattr(dynamic, "create_model", selected_model)
    async def no_workspace():
        raise AssertionError("rejected execute must not create Workspace")
    scope = WorkspaceRunScope(no_workspace)
    context = effective("ask_user")
    scope.effective_run_context = context
    graph = build_agent_graph(backend=scope.backend, workspace_session=scope, effective_run_context=context, skills_sources=())
    graph.store = InMemoryStore()
    graph.checkpointer = InMemorySaver()
    config = {"configurable": {"thread_id": str(context.thread_id)}}
    first = await graph.ainvoke({"messages": [HumanMessage(content="synthetic")]}, config=config, context=AgentRuntimeContext(model="openai:gpt-6-luna"))
    assert first.get("__interrupt__") and model.i == 1 and not scope.started
    with pytest.raises(MissingModelEnvironmentError) as error:
        await graph.ainvoke(Command(resume={"decisions": [{"type": "reject"}]}), config=config, context=AgentRuntimeContext(model="deepseek:deepseek-flash"))
    assert error.value.missing == ("DEEPSEEK_API_KEY",)
    assert model.i == 1 and not scope.started

@pytest.mark.asyncio
@pytest.mark.parametrize("url,append_body", [
    ("https://example.com/tools", True),
    ("https://example.com/tools", False),
    ("https://example.com/settings.json", False),
])
async def test_fetch_handles_mintlify_envelope_before_character_pagination(url, append_body):
    import hashlib
    import json

    import httpx
    from pydantic import SecretStr
    from src.agent.tools.client import DeepSeekWebClient, WebToolError
    from src.agent.tools.environment import ToolEnvironment
    from src.agent.tools.schemas import WebFetchInput

    envelope = json.dumps({"docsConfig": {"title": "site" * 200}, "deployment": {}, "page": {}, "chunks": []})
    body = "# Tools\n\nUseful documentation"
    content = envelope + ("\n\n" + body if append_body else "")
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json={"title": "", "content": content}))
    async with httpx.AsyncClient(transport=transport) as http:
        client = DeepSeekWebClient(http, ToolEnvironment(deepseek_search_api_key=SecretStr("synthetic")))
        request = WebFetchInput(url=url)
        if not append_body and not url.endswith(".json"):
            with pytest.raises(WebToolError, match="extraction_failed"):
                await client.fetch(request)
            return
        result = await client.fetch(request)
        expected = body if append_body else envelope
        assert result.content == expected
        assert result.total_chars == len(expected)
        assert result.next_start_char is None
        assert result.content_sha256 == hashlib.sha256(expected.encode()).hexdigest()
