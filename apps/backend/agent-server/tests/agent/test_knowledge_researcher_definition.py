from uuid import UUID

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import HumanMessage
from langgraph.graph.state import CompiledStateGraph

from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher import definition
from app.agent.params.subagents.knowledge_researcher.scope import KnowledgeResearchContext


def test_child_construction_is_local_and_uses_native_research_graph(monkeypatch):
    seen = []

    def model(environment):
        seen.append(environment)
        return FakeListChatModel(responses=["done"])

    monkeypatch.setattr(definition, "create_luna_research_model", model)
    child = definition.create_knowledge_researcher(
        model_environment=ModelEnvironment("test-key", ""),
        context=KnowledgeResearchContext(workspace_id=UUID(int=1)),
    )
    assert isinstance(child["runnable"], CompiledStateGraph)
    assert child["name"] == "knowledge-researcher"
    assert seen[0].openai_api_key == "test-key"
    assert {"initialize", "research", "verify", "deliver"} <= set(child["runnable"].nodes)
    assert all(name in child["description"] for name in
               ("search_knowledge", "read_knowledge", "browse_knowledge"))


def test_luna_medium_independent_of_composer_uses_official_responses_transport():
    model = definition.create_luna_research_model(ModelEnvironment("synthetic-key", ""))
    assert model.model_name == "gpt-6-luna"
    assert model.use_responses_api is True
    assert model.store is False
    assert model.reasoning == {"effort": "medium", "summary": "detailed"}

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
