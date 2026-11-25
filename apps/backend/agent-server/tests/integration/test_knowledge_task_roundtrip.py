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


async def test_candidate_selection_protects_each_query_head_and_batches_remaining_hits():
    from app.agent.params.subagents.knowledge_researcher.tools.decision import CandidateSelection, select_candidates

    batches = []

    class Judge:
        def with_structured_output(self, schema, *, include_raw):
            return self

        async def ainvoke(self, messages):
            batches.append(json.loads(messages[-1].content))
            return {
                "parsed": CandidateSelection(evidence_candidates=[1]),
                "raw": SimpleNamespace(usage_metadata={"total_tokens": 18}),
            }

    run = SimpleNamespace(decision_model=Judge(), tokens=0, limits=SimpleNamespace(token_budget=1000))
    heads = [
        {"query": query, "hits": [{"excerpt": f"{query}-{rank}"} for rank in range(3)]}
        for query in ("荷载", "场地")
    ]
    assert await select_candidates(heads, run) == heads
    assert not batches
    wide = [group | {"hits": group["hits"] + [{"excerpt": "补充"}]} for group in heads]
    selected = await select_candidates(wide, run)
    assert selected == [heads[0], wide[1]]
    assert [[row["query"] for row in batch] for batch in batches] == [["荷载", "场地"]]
    assert run.tokens == 18


async def test_independent_research_records_tool_calls_before_delivering_results():
    import asyncio

    from langgraph.store.memory import InMemoryStore

    from app.agent.plugin_runtime.subagents.tasks import TaskRecord, TaskRepository

    index = library("glulam-manual")
    document = member(index)
    task = TaskRecord(
        id=uuid4(), parent_thread_id=uuid4(), parent_run_id=uuid4(), workspace_id=uuid4(),
        workspace_binding_version=1, role_id="knowledge-researcher", role_name="knowledge-researcher",
        task_name="胶合木设计手册第 2.1 节", model="openai:gpt-6-luna", reasoning_effort=None,
        permission_profile="ask_user", permission_profile_revision=1,
        dispatch_id=uuid4(), status="running",
    )
    repository = TaskRepository(InMemoryStore())
    fetching = asyncio.Event()
    release = asyncio.Event()

    class Source(Authority):
        async def open_publication_snapshot(self, request):
            return snapshot((index,), (document,))

        async def read_chunks(self, context_id, request):
            fetching.set()
            await release.wait()
            return await super().read_chunks(context_id, request)

    @asynccontextmanager
    async def engine():
        yield DirectRetrieval(None, Embeddings())

    chunk = uuid4()
    evidence_id = hashlib.sha256(
        f"{document.source_revision_id}:{document.canonical_revision_id}:{chunk}:5:9".encode()
    ).hexdigest()
    child = Scripted(responses=[
        AIMessage(content="", tool_calls=[{"name": "read_evidence", "id": "original-table", "args": {
            "targets": [{"canonical_revision_id": str(document.canonical_revision_id), "source_revision_id": str(document.source_revision_id),
                         "chunk_id": str(chunk), "start": 5, "end": 9, "quote": "5 kN"}],
        }}]),
        AIMessage(content="", tool_calls=[{"name": "EvidenceDraft", "id": "draft", "args": {
            "items": [{"item_id": "table", "claim": "原表给出的荷载为 5 kN。", "evidence_ids": [evidence_id]}],
        }}]),
    ])
    graph = build_knowledge_graph(
        child, Source((document,)),
        KnowledgeResearchContext(thread_id=task.parent_thread_id, logical_run_id=task.parent_run_id),
        engine_factory=engine, delegated_task_id=str(task.id), capture_progress=repository.progress_writer(task),
    )
    running = asyncio.create_task(graph.ainvoke({"messages": [HumanMessage("核验原始表格")]}))
    try:
        await asyncio.wait_for(fetching.wait(), 5)
        progress = await repository.read_progress(task)
        assert any(message.get("tool_calls", [{}])[0].get("id") == "original-table"
                   for message in progress if message.get("tool_calls"))
        assert not running.done()
    finally:
        release.set()
        result = await running
    assert result["structured_response"]["outcome"] == "complete"
    assert result["structured_response"]["citations"][0]["evidence_id"] == evidence_id


@pytest.mark.parametrize("behavior", ["complete", "limit", "forged", "many_locators"])
async def test_native_task_returns_only_the_validated_delivery(behavior, caplog):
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
        async def read_chunks(self, context_id, request):
            result = await super().read_chunks(context_id, request)
            if behavior == "many_locators":
                chunk = result.items[0].primary
                locator, = chunk.locators
                chunk.locators = [locator.model_copy(update={"block_id": uuid4()}) for _ in range(160)]
            return result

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
    with caplog.at_level("INFO", logger=build_knowledge_graph.__module__):
        response = await parent.ainvoke({"messages": [HumanMessage(content="核验荷载")]})
    timing, = (
        json.loads(record.getMessage().removeprefix("knowledge_task_timing "))
        for record in caplog.records
        if record.getMessage().startswith("knowledge_task_timing ")
    )
    assert timing["rounds"] == (1 if behavior == "limit" else 2)
    assert timing["usage"] == 0
    assert timing["phases"]["model"]["calls"] == timing["rounds"]
    assert timing["phases"]["read_evidence"]["calls"] == 1
    assert timing["phases"]["finalize"]["calls"] == 1
    logged = json.dumps(timing, ensure_ascii=False)
    assert "荷载" not in logged
    assert "token" not in logged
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
    from app.agent.params.subagents.knowledge_researcher.schemas import KnowledgeDelivery

    model_view = json.loads(KnowledgeDelivery.model_validate(delivered).model_input_json())
    assert model_view["items"][0]["evidence_ids"] == ["E1"]
    assert model_view["citations"][0]["evidence_id"] == "E1"
    assert model_view["citations"][0]["quote"] == delivered["citations"][0]["quote"]
    assert "source_revision_id" not in model_view["citations"][0]
    assert delivered["citations"][0]["source_revision_id"]
    if behavior == "many_locators":
        assert len(delivered["citations"][0]["locators"]) == 160
        assert not delivered["deferred_items"]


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
    independent = SimpleNamespace(state={}, context=run)
    result = await tool.coroutine(runtime=independent, item_id="loads", queries=["荷载"])
    assert result[0]["query"] == "荷载"


async def test_exact_read_resolves_and_deduplicates_published_chunk_anchors():
    from app.agent.params.subagents.knowledge_researcher.contracts_generated import SafeSearchCorrelation
    from app.agent.params.subagents.knowledge_researcher.retrieval.artifact_tools import artifact_tools
    from app.agent.params.subagents.knowledge_researcher.retrieval.artifacts import ArtifactRetrieval
    from app.agent.params.subagents.knowledge_researcher.retrieval.evidence import EvidenceSession
    from app.agent.params.subagents.knowledge_researcher.retrieval.models import LocatedChunk, RetrievalResult

    index = library("exact-read")
    document = member(index)
    published = snapshot((index,), (document,))
    authority = Authority((document,))
    chunk = uuid4()

    async def current():
        return published

    class Search:
        async def locate(self, selected, location):
            assert selected.id == published.id
            if location.clause_number == "表2.2.2-1":
                return RetrievalResult(query="", hits=())
            if location.document_name == "规范":
                return RetrievalResult(query="", hits=())
            if location.standard_number:
                assert location.document_name is None
            return RetrievalResult(query="", hits=(LocatedChunk(
                excerpt="表 2.2.2-1 普通房屋",
                point_id=uuid4(), chunk_id=chunk, document_name="规范.pdf",
                document_id=document.document_id, knowledge_base_id=index.knowledge_base_id,
                canonical_revision_id=document.canonical_revision_id,
                source_revision_id=document.source_revision_id,
            ),))

    session = EvidenceSession(authority, current, SafeSearchCorrelation())
    tools = artifact_tools(ArtifactRetrieval(Search(), session))
    read = next(tool for tool in tools if tool.name == "read_evidence")
    location = {"document_name": "规范.pdf", "physical_pages": {"first": 4, "last": 4}}
    result = await read.coroutine(locations=[location, location])
    assert len(authority.reads) == 1 and len(authority.reads[0][1].targets) == 1
    (item,) = result["items"]
    assert item["primary"]["sourceLocations"][0]["physicalPage"] == 4
    assert item["primary"]["evidence_id"] in session.records
    result = await read.coroutine(locations=[{"document_name": "规范.pdf", "clause_number": "表2.2.2-1"}])
    assert result["items"][0]["primary"]["evidence_id"] == item["primary"]["evidence_id"]
    result = await read.coroutine(locations=[{"document_name": "规范", "clause_number": "表2.2.2-1"}])
    assert result["items"][0]["primary"]["evidence_id"] == item["primary"]["evidence_id"]
    result = await read.coroutine(locations=[{
        "document_name": "GB 123-2024.pdf", "standard_number": "GB123—2024", "clause_number": "2.2.2",
    }])
    assert result["items"][0]["primary"]["evidence_id"] == item["primary"]["evidence_id"]
    assert len(authority.reads) == 1


async def test_visual_read_resolves_caption_and_unique_short_name_on_the_requested_page():
    from app.agent.params.subagents.knowledge_researcher.contracts_generated import SafeSearchCorrelation
    from app.agent.params.subagents.knowledge_researcher.retrieval.artifact_tools import artifact_tools
    from app.agent.params.subagents.knowledge_researcher.retrieval.artifacts import ArtifactRetrieval
    from app.agent.params.subagents.knowledge_researcher.retrieval.evidence import EvidenceSession
    from app.agent.params.subagents.knowledge_researcher.retrieval.models import LocatedChunk, RetrievalResult

    index = library("caption-read")
    document, near_neighbor = member(index), member(index)
    published = snapshot((index,), (document, near_neighbor))
    authority = Authority((document, near_neighbor))
    calls = []

    async def current():
        return published

    class Search:
        async def locate(self, selected, location):
            calls.append(location)
            if location.document_name or location.section_title:
                return RetrievalResult(query="", hits=())
            assert location.block_type == "image"
            return RetrievalResult(query="", hits=tuple(LocatedChunk(
                point_id=uuid4(), chunk_id=uuid4(), document_name=name,
                document_id=source.document_id, knowledge_base_id=index.knowledge_base_id,
                canonical_revision_id=source.canonical_revision_id, source_revision_id=source.source_revision_id,
            ) for source, name in [(document, "木材设计手册.pdf"), (near_neighbor, "木材行业报告.pdf")]))

    with_source = ArtifactRetrieval(Search(), EvidenceSession(authority, current, SafeSearchCorrelation()))
    visual = next(tool for tool in artifact_tools(with_source) if tool.name == "read_visual")
    request = {"document_name": "木材手册", "block_type": "图3.4", "physical_pages": {"first": 4, "last": 4}}
    first = await visual.coroutine(locations=[request])
    assert json.loads(first[0])["status"] == "ok"
    assert await visual.coroutine(locations=[request]) == first
    assert len(authority.reads) == 1
    assert authority.reads[0][1].targets[0].source_revision_id == document.source_revision_id
    assert len(calls) == 3 and all(call.physical_pages.first == 4 for call in calls)


async def test_visual_read_finds_image_from_a_figure_reference_without_a_page():
    from app.agent.params.subagents.knowledge_researcher.contracts_generated import SafeSearchCorrelation
    from app.agent.params.subagents.knowledge_researcher.retrieval.artifact_tools import artifact_tools
    from app.agent.params.subagents.knowledge_researcher.retrieval.artifacts import ArtifactRetrieval
    from app.agent.params.subagents.knowledge_researcher.retrieval.evidence import EvidenceSession
    from app.agent.params.subagents.knowledge_researcher.retrieval.models import LocatedChunk, RetrievalResult

    index = library("cross-reference")
    source = member(index)
    publication = snapshot((index,), (source,))
    authority = Authority((source,))
    chunk = uuid4()

    async def current():
        return publication

    class Search:
        async def locate(self, selected, location):
            if location.section_title:
                return RetrievalResult(query="", hits=())
            if location.block_type == "image":
                assert location.physical_pages.first == 4
                assert location.canonical_revision_id == source.canonical_revision_id
                assert location.clause_number is None
            else:
                assert location.clause_number == "2.3"
            item = LocatedChunk(
                point_id=uuid4(), chunk_id=chunk, document_name="手册.pdf",
                document_id=source.document_id, knowledge_base_id=index.knowledge_base_id,
                canonical_revision_id=source.canonical_revision_id, source_revision_id=source.source_revision_id,
                excerpt="安装方式见图 2.3。", source_locations=[{"kind": "page", "physicalPage": 4}],
            )
            return RetrievalResult(query="", hits=(item,))

    tools = artifact_tools(ArtifactRetrieval(Search(), EvidenceSession(authority, current, SafeSearchCorrelation())))
    visual = next(tool for tool in tools if tool.name == "read_visual")
    response, _ = await visual.coroutine(locations=[{
        "document_name": "手册.pdf", "section_title": "图 2.3", "block_type": "image",
    }])
    assert json.loads(response)["status"] == "ok"
    assert authority.reads[0][1].targets[0].chunk_id == chunk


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


async def test_search_tool_deduplicates_page_labels_but_preserves_read_targets():
    from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
        PageLocation, SafeSearchCorrelation,
    )
    from app.agent.params.subagents.knowledge_researcher.retrieval.models import LocatedChunk, RetrievalResult
    from app.agent.params.subagents.knowledge_researcher.retrieval.tools import direct_tools

    revision, source, chunk = uuid4(), uuid4(), uuid4()
    first = PageLocation.model_validate({
        "kind": "page", "physicalPage": 13, "printedLabel": "3",
        "region": {"bbox": [10, 20, 30, 40], "coordinateSpace": "page_points"},
    })
    second = first.model_copy(update={"printed_label": "4", "physical_page": 14})
    hit = LocatedChunk(
        point_id=uuid4(), chunk_id=chunk, knowledge_base_id=uuid4(), document_id=uuid4(),
        document_name="规范.pdf", source_revision_id=source, canonical_revision_id=revision,
        source_locations=(first, first, second), excerpt="适用条件",
    )
    result = RetrievalResult(query="条文", hits=(hit,))

    class Search:
        async def search(self, *_args):
            return (result,)

    async def current():
        return None

    tool = next(item for item in direct_tools(Search(), current, None, SafeSearchCorrelation())
                if item.name == "search_lexical")
    candidate = (await tool.coroutine(queries=["条文"]))[0]["hits"][0]
    assert candidate["chunk_id"] == str(chunk)
    assert candidate["canonical_revision_id"] == str(revision)
    assert candidate["source_revision_id"] == str(source)
    assert candidate["excerpt"] == "适用条件"
    assert candidate["source_locations"] == [
        {"kind": "page", "physical_page": 13, "printed_label": "3"},
        {"kind": "page", "physical_page": 14, "printed_label": "4"},
    ]
    assert len(result.hits[0].source_locations) == 3


def test_mineru_table_proves_value_with_unit_from_the_same_column():
    from app.agent.params.subagents.knowledge_researcher.tools.analysis import contains_value

    quote = (
        "表 2.2.2-1 房屋建筑的结构设计工作年限 "
        "<table><tr><td>类别</td><td>设计工作年限(年)</td><td>重量（kg）</td></tr>"
        "<tr><td>普通房屋和构筑物</td><td>50</td><td>9</td></tr></table>"
    )
    assert contains_value(quote, 50, "年")
    assert contains_value(quote, 9, "kg")
    assert not contains_value(quote, 50, "kg")
    assert not contains_value(quote, 9, "年")
    assert not contains_value(quote, 2, "年")
    assert not contains_value(quote.replace("<td>50", '<td colspan="2">50'), 50, "年")


@pytest.mark.parametrize("repair_succeeds", [True, False])
async def test_invalid_provider_draft_does_not_discard_the_investigation(repair_succeeds):
    from langchain.agents.middleware.types import ModelRequest, ModelResponse
    from langchain.agents.structured_output import StructuredOutputValidationError
    from langgraph.runtime import Runtime

    from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
        AllActiveGlobalScope, ResearchOpenRequest, SafeSearchCorrelation,
    )
    from app.agent.params.subagents.knowledge_researcher.middleware import InvestigationMiddleware
    from app.agent.params.subagents.knowledge_researcher.schemas import EvidenceDraft
    from app.agent.params.subagents.knowledge_researcher.state import ResearchRun

    context = ResearchRun(Authority(()), ResearchOpenRequest(
        scope=AllActiveGlobalScope(kind="all_active_global"), correlation=SafeSearchCorrelation(),
    ))
    request = ModelRequest(
        model=Scripted(responses=[]),
        messages=[HumanMessage(content="查询 50 年的出处。")],
        tools=[],
        state={},
        runtime=Runtime(context=context),
    )
    calls = []
    valid = ModelResponse(result=[AIMessage(content="核验完成")], structured_response=EvidenceDraft())

    async def model(current):
        calls.append(current)
        if len(calls) == 1 or not repair_succeeds:
            raise StructuredOutputValidationError(
                "EvidenceDraft", ValueError("claim exceeded maximum length"), AIMessage(content=""),
            )
        return valid

    result = await InvestigationMiddleware().awrap_model_call(request, model)
    assert len(calls) == context.rounds == 2
    assert calls[1].tools == []
    assert "少于 200 字" in calls[1].messages[-1].content
    if repair_succeeds:
        assert result == valid and not context.stop_reason
    else:
        assert isinstance(result, AIMessage) and context.stop_reason == "model_contract_error"


def test_provider_draft_stays_in_structured_state_and_out_of_the_child_transcript():
    from langchain.agents.middleware.types import ModelResponse

    from app.agent.params.subagents.knowledge_researcher.middleware import _sanitize_child_model_response
    from app.agent.params.subagents.knowledge_researcher.schemas import EvidenceDraft

    draft = EvidenceDraft()
    response = ModelResponse(
        result=[AIMessage(content=draft.model_dump_json())],
        structured_response=draft,
    )
    sanitized = _sanitize_child_model_response(response)
    assert sanitized.structured_response == draft
    assert sanitized.result[0].content == ""


def test_read_projection_keeps_original_text_and_addresses_once_without_mutating_transcript():
    from app.agent.params.subagents.knowledge_researcher.middleware import _model_read_messages

    original = {"evidence_id": "a" * 64, "text": "确切的引句", "sourceRevisionId": "rev",
                "sourceLocations": [{"kind": "page", "physicalPage": 39, "region": {"bbox": [1, 2, 3, 4]}}],
                "locators": [{"blockId": "original-block"}]}
    payload = {"status": "ok", "items": [{"primary": original, "neighbors": [original]}]}
    message = ToolMessage(name="read_visual", tool_call_id="read", content=json.dumps(payload),
                          artifact={"visuals": ["original-reference"]})
    projected, = _model_read_messages([message])
    rows = json.loads(projected.content)["items"]
    assert rows[0]["primary"]["sourceLocations"] == [{"kind": "page", "physicalPage": 39}]
    assert rows[0]["primary"]["sourceRevisionId"] == "rev"
    assert rows[0]["primary"]["text"] == "确切的引句"
    assert rows[0]["neighbors"] == [{"evidence_id": "a" * 64}]
    assert projected.artifact == message.artifact
    assert json.loads(message.content) == payload


def test_citation_quotes_the_requested_clause_past_the_preview_boundary():
    from app.agent.params.subagents.knowledge_researcher.finalize import _citation_quote

    target = "屋面支撑与主体构件应采用螺栓连接。"
    source = "条款前文。" * 110 + target + "条款下文。" * 50
    quote = _citation_quote(source, [f"原文规定{target}"])
    assert target in quote and quote in source and len(quote) <= 400


def test_coefficient_name_is_not_a_unit_when_the_original_contains_the_value():
    from app.agent.params.subagents.knowledge_researcher.finalize import _coefficient_value
    from app.agent.params.subagents.knowledge_researcher.schemas import Finding

    clause = "积雪分布系数在屋面坡度大于等于60°时应为0。"
    item = Finding(item_id="snow", claim=f"原文为「{clause}」", value=0,
                   unit="积雪分布系数", evidence_ids=("a" * 64,))
    result = _coefficient_value(item, f"4.5.4\n{clause}")
    assert result is not None and result.value == 0 and result.unit is None
    assert _coefficient_value(item, clause.replace("为0。", "为1。")) is None
    assert _coefficient_value(item.model_copy(update={"unit": "kN"}), clause) is None


@pytest.mark.parametrize("shown", [False, True])
async def test_figure_only_dimension_stays_in_the_observation_when_image_was_shown(shown):
    from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
        AllActiveGlobalScope, ResearchOpenRequest, SafeSearchCorrelation, VisualEvidenceReference,
    )
    from app.agent.params.subagents.knowledge_researcher.finalize import finalize_delivery
    from app.agent.params.subagents.knowledge_researcher.retrieval.evidence import EvidenceRead
    from app.agent.params.subagents.knowledge_researcher.state import ResearchRun
    from tests.agent.test_knowledge_context_delivery import VISUAL

    index = library("figure")
    document = member(index)
    ref = VisualEvidenceReference.model_validate(VISUAL | {"canonicalRevisionId": str(document.canonical_revision_id)})

    class Source(Authority):
        async def open_publication_snapshot(self, request):
            return snapshot((index,), (document,))

        async def read_chunks(self, context_id, request):
            result = await super().read_chunks(context_id, request)
            result.items[0].primary.visuals = [ref]
            return result

    run = ResearchRun(Source((document,)), ResearchOpenRequest(
        scope=AllActiveGlobalScope(kind="all_active_global"), correlation=SafeSearchCorrelation(),
    ))
    read = await run.evidence.read(EvidenceRead(targets=[{
        "canonical_revision_id": document.canonical_revision_id, "source_revision_id": document.source_revision_id,
        "chunk_id": uuid4(),
    }]))
    identifier = read["items"][0]["primary"]["evidence_id"]
    if shown:
        run.shown_visuals.add(ref.model_dump_json())
    claim = "原图标注为 13 mm。"
    state = {"structured_response": {"items": [{
        "item_id": "figure", "claim": claim, "value": 13, "unit": "mm", "evidence_ids": [identifier],
    }]}}
    delivery = await finalize_delivery(state, run, None)
    if shown:
        assert delivery.items[0].claim == claim and delivery.items[0].value is None
        assert delivery.citations[0].locators
    else:
        assert not delivery.items
