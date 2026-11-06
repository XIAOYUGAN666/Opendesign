import pytest

from uuid import UUID

from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher import definition
from app.agent.params.subagents.knowledge_researcher.scope import (
    KnowledgeResearchContext,
)
from langchain.agents import create_agent as official_create_agent
from langchain_core.language_models.fake_chat_models import (
    FakeListChatModel,
    FakeMessagesListChatModel,
)
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph.state import CompiledStateGraph


def test_child_construction_is_local_and_has_only_search_tool(monkeypatch) -> None:
    model_environments: list[ModelEnvironment] = []

    def fake_model(environment: ModelEnvironment):
        model_environments.append(environment)
        return FakeListChatModel(responses=["done"])

    monkeypatch.setattr(definition, "create_luna_research_model", fake_model)
    child = definition.create_knowledge_researcher(
        model_environment=ModelEnvironment(
            openai_api_key="test-key", deepseek_api_key=""
        ),
        context=KnowledgeResearchContext(workspace_id=UUID(int=1)),
    )
    assert isinstance(child["runnable"], CompiledStateGraph)
    assert child["name"] == "knowledge-researcher"
    assert len(model_environments) == 1
    assert model_environments[0].openai_api_key == "test-key"
    assert "tools" in child["runnable"].nodes
    assert "search_knowledge" in child["description"]
    assert "Neo4j" not in child["description"]


def test_knowledge_exposes_the_native_compiled_graph():
    child = definition.create_knowledge_researcher(
        model_environment=ModelEnvironment("fixture", "fixture"),
        context=KnowledgeResearchContext(),
        model=FakeListChatModel(responses=["done"]),
    )
    assert isinstance(child["runnable"], CompiledStateGraph)
    assert "tools" in child["runnable"].nodes


async def test_knowledge_child_model_receives_only_business_tool():
    from app.agent.params.subagents.knowledge_researcher.visuals import (
        KnowledgeVisualScopeMiddleware,
    )
    from deepagents import create_deep_agent

    from tests.fixtures.knowledge_subagent_agent import (
        DeterministicChildModel,
        DeterministicParentModel,
        SyntheticSearchClient,
    )

    bound = []

    class Model(DeterministicChildModel):
        def bind_tools(self, tools, **kwargs):
            bound.append(
                {
                    tool.get("name", tool.get("function", {}).get("name"))
                    if isinstance(tool, dict)
                    else tool.name
                    for tool in tools
                }
            )
            return super().bind_tools(tools, **kwargs)

    child = definition.create_knowledge_researcher(
        model_environment=ModelEnvironment("fixture", "fixture"),
        context=KnowledgeResearchContext(),
        model=Model(),
        client=SyntheticSearchClient(),
    )
    graph = create_deep_agent(
        model=DeterministicParentModel(),
        subagents=[child],
        middleware=[
            KnowledgeVisualScopeMiddleware(knowledge_subagent_name=child["name"])
        ],
    )
    await graph.ainvoke({"messages": [HumanMessage(content="知识库成功")]})
    assert bound and all(names == {"search_knowledge"} for names in bound), bound


class ToolCallingFakeModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self


async def test_compiled_child_returns_normal_text(monkeypatch):
    model = ToolCallingFakeModel(responses=[AIMessage(content="普通检索结论")])
    child = definition.create_knowledge_researcher(
        model_environment=ModelEnvironment("fixture", "fixture"),
        context=KnowledgeResearchContext(),
        model=model,
    )
    result = await child["runnable"].ainvoke({"messages": [HumanMessage(content="go")]})
    assert result["messages"][-1].content == "普通检索结论"
    assert "structured_response" not in result


def test_fixed_luna_model_uses_official_responses_transport() -> None:
    model = definition.create_luna_research_model(
        ModelEnvironment(openai_api_key="synthetic-key", deepseek_api_key="")
    )
    assert model.model_name == "gpt-6-luna"
    assert model.use_responses_api is True
    assert model.reasoning == {"effort": "low", "summary": "detailed"}


async def test_child_run_deadline_is_private_but_persisted_for_resume(
    monkeypatch,
) -> None:
    model = ToolCallingFakeModel(responses=[AIMessage(content="no evidence")])
    monkeypatch.setattr(definition, "create_luna_research_model", lambda *_: model)
    saver = InMemorySaver()
    monkeypatch.setattr(
        definition,
        "create_agent",
        lambda **kwargs: official_create_agent(**kwargs, checkpointer=saver),
    )
    child = definition.create_knowledge_researcher(
        model_environment=ModelEnvironment(
            openai_api_key="test-key", deepseek_api_key=""
        ),
        context=KnowledgeResearchContext(),
    )
    config = {"configurable": {"thread_id": "deadline-test"}}
    graph = child["runnable"]
    result = await graph.ainvoke(
        {"messages": [HumanMessage(content="go")]},
        config=config,
    )
    assert "knowledge_deadline" not in result
    checkpoint = saver.get_tuple(config)
    assert checkpoint is not None
    assert isinstance(
        checkpoint.checkpoint["channel_values"]["knowledge_deadline"], float
    )

@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["sync", "async"])
async def test_researcher_missing_openai_key_fails_only_on_model_call_without_http(monkeypatch, mode):
    from unittest.mock import AsyncMock, Mock
    from app.agent.params.model.environment import MissingModelEnvironmentError
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    model = definition.create_luna_research_model(ModelEnvironment("", "synthetic-deepseek"))
    sync_send, async_send = Mock(), AsyncMock()
    monkeypatch.setattr(model.root_client._client, "send", sync_send)
    monkeypatch.setattr(model.root_async_client._client, "send", async_send)
    with pytest.raises(MissingModelEnvironmentError) as error:
        if mode == "sync":
            model.invoke([HumanMessage(content="synthetic")])
        else:
            await model.ainvoke([HumanMessage(content="synthetic")])
    assert error.value.missing == ("OPENAI_API_KEY",)
    sync_send.assert_not_called()
    async_send.assert_not_called()

@pytest.mark.asyncio
async def test_missing_openai_key_fails_when_knowledge_child_is_invoked(monkeypatch):
    from unittest.mock import AsyncMock, Mock
    from app.agent.params.model.environment import MissingModelEnvironmentError
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    model = definition.create_luna_research_model(ModelEnvironment("", "synthetic-deepseek"))
    sync_send, async_send = Mock(), AsyncMock()
    monkeypatch.setattr(model.root_client._client, "send", sync_send)
    monkeypatch.setattr(model.root_async_client._client, "send", async_send)
    child = definition.create_knowledge_researcher(model_environment=ModelEnvironment("", "synthetic-deepseek"), context=KnowledgeResearchContext(), model=model)
    with pytest.raises(MissingModelEnvironmentError) as error:
        await child["runnable"].ainvoke({"messages": [HumanMessage(content="synthetic knowledge question")]})
    assert error.value.missing == ("OPENAI_API_KEY",)
    sync_send.assert_not_called()
    async_send.assert_not_called()
