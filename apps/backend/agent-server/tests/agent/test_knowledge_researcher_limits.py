import asyncio
from uuid import UUID

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.errors import NodeCancelledError

from app.agent.params.subagents.knowledge_researcher import definition
from app.agent.params.subagents.knowledge_researcher.client import KnowledgeSearchClientError
from app.agent.params.subagents.knowledge_researcher.scope import KnowledgeResearchContext
from tests.agent.test_knowledge_research_graph import EvidenceApi, ResearchModel, _draft, _read_response

CONTEXT = KnowledgeResearchContext(thread_id=UUID(int=5), logical_run_id=UUID(int=6))


@pytest.mark.asyncio
async def test_gap_drives_only_one_additional_research_pass(monkeypatch):
    monkeypatch.setattr(definition, "current_activity_task_id", lambda: "task-1")
    api = EvidenceApi()
    graph = definition.build_knowledge_graph(
        ResearchModel(responses=[_read_response(), _draft(gaps=("units_unknown",)), _draft()]),
        api,
        CONTEXT,
    )
    result = await graph.ainvoke({"messages": [HumanMessage(content="公式的单位是什么")]})
    # Each pass checks evidence before and after the model call, then validates delivery.
    assert api.calls == ["open", "read", *(["validate"] * 6)]
    assert result["structured_response"]["gaps"] == []
    assert "deadline" not in result and "pass_count" not in result


@pytest.mark.asyncio
async def test_program_errors_and_cancellation_are_not_business_failures(monkeypatch):
    monkeypatch.setattr(definition, "current_activity_task_id", lambda: "task-1")
    for error in (RuntimeError("program failure"), asyncio.CancelledError()):
        class FailingApi(EvidenceApi):
            async def read(self, context_id, request):
                raise error

        graph = definition.build_knowledge_graph(
            ResearchModel(responses=[_read_response(), _draft()]), FailingApi(), CONTEXT,
        )
        expected = NodeCancelledError if isinstance(error, asyncio.CancelledError) else type(error)
        with pytest.raises(expected):
            await graph.ainvoke({"messages": [HumanMessage(content="formula")]})


@pytest.mark.asyncio
async def test_failed_context_never_invokes_model(monkeypatch):
    monkeypatch.setattr(definition, "current_activity_task_id", lambda: "task-1")

    class FailingApi(EvidenceApi):
        async def open(self, request):
            raise KnowledgeSearchClientError("research_context_unavailable")

    graph = definition.build_knowledge_graph(
        ResearchModel(responses=[AIMessage(content="must not appear")]), FailingApi(), CONTEXT,
    )
    result = await graph.ainvoke({"messages": [HumanMessage(content="formula")]})
    assert result["structured_response"]["gaps"] == ["research_context_unavailable"]
    assert "must not appear" not in str(result)
