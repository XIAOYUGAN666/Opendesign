from uuid import UUID

from deepagents.middleware.subagents import CompiledSubAgent
from langchain.agents import create_agent as official_create_agent
from langchain.agents.structured_output import ToolStrategy
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher import definition
from app.agent.params.subagents.knowledge_researcher.schemas import KnowledgeResearchDraft
from app.agent.params.subagents.knowledge_researcher.scope import KnowledgeResearchContext


def test_child_construction_is_local_and_has_only_search_tool(monkeypatch) -> None:
    model_environments: list[ModelEnvironment] = []

    def fake_model(environment: ModelEnvironment):
        model_environments.append(environment)
        return FakeListChatModel(responses=["done"])

    monkeypatch.setattr(definition, "create_luna_research_model", fake_model)
    child = definition.create_knowledge_researcher(
        model_environment=ModelEnvironment(openai_api_key="test-key", deepseek_api_key=""),
        context=KnowledgeResearchContext(workspace_id=UUID(int=1)),
    )
    assert set(child) == CompiledSubAgent.__required_keys__
    assert child["name"] == "knowledge-researcher"
    assert len(model_environments) == 1
    assert model_environments[0].openai_api_key == "test-key"
    assert "tools" in child["runnable"].wrapped_graph.nodes
    assert "search_knowledge" in child["description"]
    assert "Neo4j" not in child["description"]


def test_response_strategy_uses_strict_result_schema() -> None:
    strategy = ToolStrategy(KnowledgeResearchDraft)
    assert strategy.schema is KnowledgeResearchDraft


class ToolCallingFakeModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self


async def test_compiled_child_rejects_model_result_without_tool_evidence(monkeypatch) -> None:
    model = ToolCallingFakeModel(responses=[AIMessage(content="", tool_calls=[{
        "id": "research-result", "name": "KnowledgeResearchDraft",
        "args": {
            "status": "success", "answer": "Invented [E1]",
            "cited_evidence_ids": ["E1"], "limitations": [],
            "termination_reason": "completed",
        },
    }])])
    monkeypatch.setattr(definition, "create_luna_research_model", lambda *_: model)
    child = definition.create_knowledge_researcher(
        model_environment=ModelEnvironment(openai_api_key="test-key", deepseek_api_key=""),
        context=KnowledgeResearchContext(),
    )
    result = await child["runnable"].ainvoke({"messages": [HumanMessage(content="go")]})
    assert result["structured_response"].status == "failed"
    assert result["structured_response"].termination_reason == "invalid_evidence_result"
    assert result["structured_response"].attempts.model_calls == 1


def test_fixed_luna_model_uses_official_responses_transport() -> None:
    model = definition.create_luna_research_model(
        ModelEnvironment(openai_api_key="synthetic-key", deepseek_api_key="")
    )
    assert model.model_name == "gpt-5.6-luna"
    assert model.use_responses_api is True
    assert model.reasoning_effort == "low"


async def test_child_run_deadline_is_private_but_persisted_for_resume(monkeypatch) -> None:
    model = ToolCallingFakeModel(responses=[AIMessage(content="no evidence")])
    monkeypatch.setattr(definition, "create_luna_research_model", lambda *_: model)
    saver = InMemorySaver()
    monkeypatch.setattr(
        definition, "create_agent", lambda **kwargs: official_create_agent(**kwargs, checkpointer=saver)
    )
    child = definition.create_knowledge_researcher(
        model_environment=ModelEnvironment(openai_api_key="test-key", deepseek_api_key=""),
        context=KnowledgeResearchContext(),
    )
    config = {"configurable": {"thread_id": "deadline-test"}}
    result = await child["runnable"].ainvoke(
        {"messages": [HumanMessage(content="go")]},
        config=config,
    )
    assert "knowledge_deadline" not in result
    checkpoint = saver.get_tuple(config)
    assert checkpoint is not None
    assert isinstance(checkpoint.checkpoint["channel_values"]["knowledge_deadline"], float)
