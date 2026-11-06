import pytest

def test_child_web_tools_have_the_same_gate():
    from app.agent.params.subagents.factory import create_subagents_param
    from app.agent.params.model.environment import ModelEnvironment
    from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware
    from tests.agent.test_web_approval import effective
    child = create_subagents_param(model_environment=ModelEnvironment(openai_api_key="synthetic", deepseek_api_key="synthetic"), effective_run_context=effective("full_access"))[0]
    assert any(isinstance(item, ApprovalPolicyMiddleware) for item in child["middleware"])

@pytest.mark.asyncio
@pytest.mark.parametrize("enabled,expected_calls", [(True, 1), (False, 0)])
async def test_child_graph_uses_frozen_intent_and_approval(monkeypatch, enabled, expected_calls):
    import httpx
    from deepagents.middleware.subagents import create_sub_agent
    from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
    from langchain_core.messages import AIMessage, HumanMessage
    from langgraph.store.memory import InMemoryStore
    from app.agent.params.model.environment import ModelEnvironment
    from app.agent.params.subagents.factory import create_subagents_param
    from app.agent.params.tools.factory import create_tools_param
    from app.agent.params.tools import client as client_module
    from tests.agent.test_web_approval import effective

    class Model(FakeMessagesListChatModel):
        def bind_tools(self, tools, **kwargs):
            return self

    calls = []
    async def transport(request):
        calls.append(request)
        return httpx.Response(200, json={"results": []})
    monkeypatch.setenv("DEEPSEEK_SEARCH_API_KEY", "synthetic-test-key")
    monkeypatch.setattr(client_module, "_new_web_http_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(transport), trust_env=False))
    context = effective("full_access", enabled=enabled)
    child = create_subagents_param(model_environment=ModelEnvironment("synthetic", "synthetic"), effective_run_context=context)[0]
    model = Model(responses=[AIMessage(content="", tool_calls=[{"name": "web_search", "id": "child-1", "args": {"query": "official docs"}}]), AIMessage(content="done")])
    graph = create_sub_agent({**child, "model": model, "tools": create_tools_param()})
    graph.store = InMemoryStore()
    output = await graph.ainvoke({"messages": [HumanMessage(content="search official docs")]})
    assert len(calls) == expected_calls, [(m.type, m.content) for m in output["messages"]]
    tool_message = next(message for message in output["messages"] if message.type == "tool")
    assert tool_message.status == ("success" if enabled else "error")

@pytest.mark.asyncio
@pytest.mark.parametrize("requested", [None, "deepseek:deepseek-flash"])
async def test_independent_child_with_missing_deepseek_never_runs_openai(monkeypatch, requested):
    from unittest.mock import AsyncMock, Mock
    from deepagents.middleware.subagents import create_sub_agent
    from langchain_core.messages import HumanMessage
    from langchain_openai import ChatOpenAI
    from app.agent.params.model.environment import ModelEnvironment, MissingModelEnvironmentError
    from app.agent.params.model.factory import create_model_param
    from app.agent.params.context_schema import AgentRuntimeContext
    from app.agent.params.subagents.factory import create_subagents_param
    from app.agent.params.tools.factory import create_tools_param
    from tests.agent.test_web_approval import effective
    environment = ModelEnvironment("synthetic-openai", "")
    model = create_model_param(model_environment=environment)
    assert model.model == "deepseek-flash"
    sync_send, async_send, openai_model = Mock(), AsyncMock(), AsyncMock()
    monkeypatch.setattr(model.client._client, "send", sync_send)
    monkeypatch.setattr(model.async_client._client, "send", async_send)
    monkeypatch.setattr(ChatOpenAI, "_agenerate", openai_model)
    child = create_subagents_param(model_environment=environment, effective_run_context=effective("full_access"))[0]
    graph = create_sub_agent({**child, "model": model, "tools": create_tools_param()})
    with pytest.raises(MissingModelEnvironmentError) as error:
        await graph.ainvoke({"messages": [HumanMessage(content="synthetic")]}, context=AgentRuntimeContext(model=requested) if requested else AgentRuntimeContext())
    assert error.value.missing == ("DEEPSEEK_API_KEY",)
    sync_send.assert_not_called()
    async_send.assert_not_called()
    openai_model.assert_not_called()
