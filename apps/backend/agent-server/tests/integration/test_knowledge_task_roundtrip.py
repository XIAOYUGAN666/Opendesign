import hashlib
from dataclasses import replace
import json
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest

from deepagents import create_deep_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.agent.params.middleware.run_activity import RunActivityMiddleware
from app.agent.params.subagents.knowledge_researcher.definition import build_knowledge_graph
from app.agent.params.subagents.knowledge_researcher.retrieval.engine import DirectRetrieval
from app.agent.params.subagents.knowledge_researcher.scope import KnowledgeResearchContext
from tests.agent.test_knowledge_artifact_evidence import Authority
from tests.agent.test_knowledge_direct_retrieval import Embeddings, library, member, snapshot


class Scripted(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


@pytest.mark.parametrize("behavior", ["complete", "limit", "forged"])
async def test_native_task_returns_only_the_validated_delivery(behavior):
    from app.agent.params.subagents.knowledge_researcher.config import LIMITS
    index = library("native-fixture")
    document = member(index)
    current = snapshot((index,), (document,))
    chunk = uuid4()
    thread, run = uuid4(), uuid4()
    evidence_id = hashlib.sha256(
        f"{document.source_revision_id}:{document.canonical_revision_id}:{chunk}:5:9".encode()
    ).hexdigest()

    class Source(Authority):
        async def open_publication_snapshot(self, request):
            assert request.scope.kind == "all_active_global"
            assert request.correlation.task_tool_call_id.root == "task-fixture"
            return current

    @asynccontextmanager
    async def engine():
        yield DirectRetrieval(None, Embeddings())

    observed = []

    class Child(Scripted):
        def _generate(self, messages, *args, **kwargs):
            observed[:] = [message.content for message in messages if isinstance(message, ToolMessage)]
            return super()._generate(messages, *args, **kwargs)

    child = Child(responses=[
        AIMessage(content="", tool_calls=[{"name": "read_evidence", "id": "read-one", "args": {
            "targets": [{"canonical_revision_id": str(document.canonical_revision_id), "source_revision_id": str(document.source_revision_id),
                         "chunk_id": str(chunk), "start": 5, "end": 9, "quote": "5 kN"}],
        }}]),
        AIMessage(content="", tool_calls=[{"name": "EvidenceDraft", "id": "draft-one", "args": {
            "items": [{"item_id": "load", "claim": "指定条件的荷载为 5 kN。", "value": 5, "unit": "kN",
                       "evidence_ids": ["a" * 64 if behavior == "forged" else evidence_id]}],
        }}]),
    ])
    source = Source((document,))
    graph = build_knowledge_graph(child, source, KnowledgeResearchContext(thread_id=thread, logical_run_id=run),
                                  engine_factory=engine, limits=replace(LIMITS, rounds=1) if behavior == "limit" else LIMITS)
    parent = create_deep_agent(
        model=Scripted(responses=[
            AIMessage(content="", tool_calls=[{"name": "task", "id": "task-fixture",
                                               "args": {"description": "核验荷载", "subagent_type": "knowledge-researcher"}}]),
            AIMessage(content="合成任务完成"),
        ]),
        subagents=[{"name": "knowledge-researcher", "description": "查企业资料", "mode": "isolated", "runnable": graph}],
        middleware=[RunActivityMiddleware(scope="root", effective_run_context=None)],
    )
    response = await parent.ainvoke({"messages": [HumanMessage(content="核验荷载")]})
    message, = (message for message in response["messages"] if isinstance(message, ToolMessage))
    delivered = json.loads(message.content)
    assert "附录" not in message.content
    if behavior == "forged":
        assert delivered["outcome"] == "no_evidence"
        assert not delivered["items"] and not delivered["citations"]
        assert delivered["gaps"][0]["reason"] == "insufficient_evidence"
        return
    if behavior == "limit":
        assert delivered["outcome"] == "partial"
        assert delivered["stop_reason"] == "round_limit"
        assert delivered["items"][0]["claim"] == "5 kN"
    else:
        assert delivered["outcome"] == "complete", (delivered, source.reads, observed)
        assert delivered["items"][0]["value"] == 5
    assert delivered["citations"][0]["evidence_id"] == evidence_id
    assert delivered["citations"][0]["quote"] == "5 kN"
    assert delivered["citations"][0]["locations"][0]["physicalPage"] == 4


async def test_snapshot_controls_tool_availability_and_escopes_reads():
    from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
        AllActiveGlobalScope, ResearchOpenRequest, SafeSearchCorrelation,
    )
    from app.agent.params.subagents.knowledge_researcher.state import ResearchRun
    from app.agent.params.subagents.knowledge_researcher.tools import research_tools
    from app.agent.params.subagents.knowledge_researcher.retrieval.models import RetrievalResult

    index = library("fixture-tools")
    document = member(index).model_copy(update={"artifact_kinds": ["page_index", "claims"]})

    class Source(Authority):
        async def open_publication_snapshot(self, request):
            return snapshot((index,), (document,))

    class Search:
        async def search(self, snapshot, request, mode):
            return [RetrievalResult(query=query, hits=()) for query in request.queries]

    run = ResearchRun(Source((document,)), ResearchOpenRequest(
        scope=AllActiveGlobalScope(kind="all_active_global"), correlation=SafeSearchCorrelation(),
    ))
    tools = {tool.name: tool for tool in await research_tools(Search(), run)}
    assert {"search_hybrid", "list_document_outline", "search_compiled_claims"} <= tools.keys()
    assert "wiki_query" not in tools and "graph_explore" not in tools
    tool = tools["search_lexical"]
    for candidate in tools.values():
        assert "runtime" not in candidate.tool_call_schema.model_json_schema()["properties"]
    state = {"research_items": [
        {"item_id": "site", "question": "核验场地"}, {"item_id": "coefficient", "question": "核验系数", "depends_on": ["site"]},
    ]}
    runtime = SimpleNamespace(state=state, context=run)
    assert await tool.coroutine(runtime=runtime, item_id="coefficient", queries=["系数"]) == {
        "status": "waiting_for_evidence", "items": ["site"],
    }
    assert await tool.coroutine(runtime=runtime, queries=["系数"]) == {
        "status": "select_research_item", "items": ["site", "coefficient"],
    }
    result = await tool.coroutine(runtime=runtime, item_id="site", queries=["场地"])
    assert result[0]["query"] == "场地"


async def test_analysis_requires_current_original_value_and_unit():
    from app.agent.params.subagents.knowledge_researcher.tools.analysis import CalculatedInput, analyze_evidence
    from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
        ResearchOpenRequest, SafeSearchCorrelation, AllActiveGlobalScope,
    )
    from app.agent.params.subagents.knowledge_researcher.state import ResearchRun

    index = library("calculation")
    document = member(index)

    class Source(Authority):
        async def open_publication_snapshot(self, request):
            return snapshot((index,), (document,))

    from app.agent.params.subagents.knowledge_researcher.retrieval.evidence import EvidenceRead
    run = ResearchRun(Source((document,)), ResearchOpenRequest(
        scope=AllActiveGlobalScope(kind="all_active_global"), correlation=SafeSearchCorrelation(),
    ))
    read = await run.evidence.read(EvidenceRead(targets=[{
        "canonical_revision_id": document.canonical_revision_id, "source_revision_id": document.source_revision_id,
        "chunk_id": uuid4(), "start": 5, "end": 9, "quote": "5 kN",
    }]))
    evidence_id = read["items"][0]["primary"]["evidence_id"]
    arguments = {"program": "return inputs.load.value * 2;", "output_unit": "kN", "runtime": SimpleNamespace(context=run)}
    supported = CalculatedInput(name="load", value=5, unit="kN", evidence_id=evidence_id)
    accepted = await analyze_evidence.coroutine(inputs=[supported], **arguments)
    assert accepted["value"] == 10 and accepted["evidence_ids"] == (evidence_id,)
    assert accepted["calculation_id"] in run.calculations
    rejected = await analyze_evidence.coroutine(inputs=[supported.model_copy(update={"unit": "N"})], **arguments)
    assert rejected["status"] == "input_evidence_unavailable"
