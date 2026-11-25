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
from app.agent.params.subagents.knowledge_researcher.retrieval.models import LocatedChunk, RetrievalResult
from app.agent.params.subagents.knowledge_researcher.scope import KnowledgeResearchContext
from tests.agent.test_knowledge_artifact_evidence import Authority
from tests.agent.test_knowledge_direct_retrieval import Embeddings, library, member, snapshot


class Scripted(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


class EmptyRetrieval(DirectRetrieval):
    def __init__(self):
        super().__init__(None, Embeddings())

    async def search(self, snapshot, request, mode):
        return tuple(RetrievalResult(query=query, hits=()) for query in request.queries)


@pytest.mark.parametrize("missing", [[], ["还缺少另一版本的规定"]])
@pytest.mark.parametrize("chunk_count", [1, 2])
async def test_published_chunks_are_answered_and_checked_before_investigation(missing, chunk_count):
    index = library("prefetch")
    document = member(index)
    chunks = [uuid4() for _ in range(chunk_count)]
    calls = []

    class Source(Authority):
        async def open_publication_snapshot(self, request):
            return snapshot((index,), (document,))

    class Search(EmptyRetrieval):
        async def search(self, snapshot, request, mode):
            assert mode == "hybrid"
            calls.append("prefetch")
            return (RetrievalResult(query=request.queries[0], hits=(LocatedChunk(
                point_id=uuid4(), chunk_id=chunk, knowledge_base_id=document.knowledge_base_id,
                document_id=document.document_id, source_revision_id=document.source_revision_id,
                canonical_revision_id=document.canonical_revision_id, document_name="荷载规定.pdf",
            ) for chunk in chunks)),)

    class Composer:
        def with_structured_output(self, schema, **kwargs):
            async def invoke(messages, config):
                assert "nostream" in config["tags"]
                calls.append(schema.__name__)
                packet = json.loads(messages[-1].content)
                if schema.__name__ == "DeliveryReview":
                    assert [item["value"] for item in packet["delivery"]["items"]] == [5] * chunk_count
                    parsed = {"missing": missing}
                else:
                    assert len(packet["evidence"]) == chunk_count and all(row["full_read"] for row in packet["evidence"])
                    parsed = {"research_items": [{"item_id": f"load-{i}", "question": "荷载原文", "deliverable": "source_text"}
                                                  for i in range(chunk_count)],
                              "items": [{"item_id": f"load-{i}", "claim": "荷载为 5 kN。", "value": 5, "unit": "kN",
                                         "evidence_ids": [source["evidence_id"]]}
                                        for i, source in enumerate(packet["evidence"])]}
                return {"parsed": parsed, "raw": AIMessage(content="")}
            return SimpleNamespace(ainvoke=invoke)

    @asynccontextmanager
    async def engine():
        yield Search()

    explorer = Scripted(responses=[AIMessage(content="调查未取得证据"), AIMessage(content="")])
    graph = build_knowledge_graph(
        explorer, Source((document,)), KnowledgeResearchContext(thread_id=uuid4(), logical_run_id=uuid4()),
        engine_factory=engine, delegated_task_id=str(uuid4()), audit_model=Composer(),
    )
    result = await graph.ainvoke({"messages": [HumanMessage("查询荷载数值和单位")]})
    assert calls == ["prefetch", "RetrievedAnswer", "DeliveryReview"]
    assert explorer.i == bool(missing)
    delivery = result["full_knowledge_delivery"]
    assert delivery["outcome"] == ("no_evidence" if missing else "complete")
    if not missing:
        assert [item["value"] for item in delivery["items"]] == [5] * chunk_count
        assert [source["chunk_id"] for source in delivery["citations"]] == list(map(str, chunks))
        assert "5 kN" in delivery["source_texts"][0]["text"]
    assert [message.text for message in result["messages"] if isinstance(message, HumanMessage)] == ["查询荷载数值和单位"]


@pytest.mark.parametrize(("semantic_review", "improved"), [(False, True), (True, True), (False, False)])
async def test_numeric_delivery_composes_once_without_reopening_investigation(semantic_review, improved):
    document = member(index := library("coverage-test"))
    chunk, thread, parent_run, task = (uuid4() for _ in range(4))
    evidence_id = hashlib.sha256(
        f"{document.source_revision_id}:{document.canonical_revision_id}:{chunk}:5:9".encode()
    ).hexdigest()
    reads = []
    reviews = []
    compositions = []
    announcements = []

    async def announce(text):
        announcements.append(text)

    class Auditor:
        def with_structured_output(self, schema, **kwargs):
            async def invoke(messages, config):
                packet = json.loads(messages[-1].content)
                if schema.__name__ == "DeliveryReview":
                    reviews.append(packet)
                    missing = [] if packet["delivery"]["items"][0].get("value") == 5 else ["给出实际的荷载数值和单位"]
                    parsed = {"missing": missing}
                else:
                    compositions.append(packet)
                    assert packet["previous"]["items"][0]["evidence_ids"] == [evidence_id]
                    parsed = {"items": [{"item_id": "load", "claim": "荷载为 5 kN。" if improved else "规定了荷载。",
                                         "value": 5 if improved else None, "unit": "kN" if improved else None,
                                         "evidence_ids": [evidence_id]}]}
                return {"raw": AIMessage(content=""), "parsed": parsed}
            return SimpleNamespace(ainvoke=invoke)

    class Source(Authority):
        async def open_publication_snapshot(self, request):
            return snapshot((index,), (document,))

        async def read_chunks(self, context_id, request):
            reads.append(request)
            return await super().read_chunks(context_id, request)

    @asynccontextmanager
    async def engine():
        yield EmptyRetrieval()

    def call(name, identifier, **args):
        return AIMessage(content="", tool_calls=[{"name": name, "id": identifier, "args": args}])

    child = Scripted(responses=[
        call("update_research_plan", "plan", items=[{
            "item_id": "load", "question": "条款中的荷载数值和单位",
            "deliverable": "finding" if semantic_review else "values",
        }]),
        call("read_evidence", "read", targets=[{
            "canonical_revision_id": str(document.canonical_revision_id),
            "source_revision_id": str(document.source_revision_id),
            "chunk_id": str(chunk), "start": 5, "end": 9, "quote": "5 kN",
        }], item_id="load"),
        call("EvidenceDraft", "overview", items=[{
            "item_id": "load", "claim": "该条款规定了荷载。", "evidence_ids": [evidence_id],
        }]),
    ])
    graph = build_knowledge_graph(
        child, Source((document,)), KnowledgeResearchContext(thread_id=thread, logical_run_id=parent_run),
        engine_factory=engine, delegated_task_id=str(task), audit_model=Auditor(),
        capture_review=announce,
    )
    result = await graph.ainvoke({"messages": [HumanMessage("报告条款中的荷载数值和单位")]})
    assert result["structured_response"]["outcome"] == ("complete" if improved else "partial")
    assert result["structured_response"]["items"][0]["value"] == (5 if improved else None)
    assert result["full_knowledge_delivery"]["items"] == result["structured_response"]["items"]
    assert len(reads) == 1
    assert len(compositions) == 1
    assert len(reviews) == (2 if semantic_review else int(improved))
    assert len(announcements) == 1 and "荷载数值" in announcements[0]


def test_delivery_pages_keep_original_values_and_pick_up_where_the_last_page_ended():
    from app.agent.params.subagents.knowledge_researcher.finalize import delivery_page
    from app.agent.params.subagents.knowledge_researcher.schemas import Finding, KnowledgeDelivery

    findings = tuple(Finding(item_id="table" if n < 12 else "other", claim=f"第 {n + 1} 行",
                             value=n + 1, evidence_ids=("a" * 64,)) for n in range(13))
    full = KnowledgeDelivery(outcome="complete", stop_reason="evidence_complete", items=findings)
    first = delivery_page(full, ["table"], 0)
    assert first.next_offset == 8
    second = delivery_page(full, ["table"], first.next_offset)
    assert second.next_offset is None
    assert (*first.items, *second.items) == findings[:12]
    assert delivery_page(full, ["unknown"], 0) is None

    transcript = "表格原文\n" * 9000
    full = full.model_copy(update={"items": (findings[0].model_copy(update={"value": transcript}),)})
    parts = []
    cursor = 0
    while cursor is not None:
        page = delivery_page(full, ["table"], cursor)
        parts.extend(item.value for item in page.items)
        cursor = page.next_offset
    assert all(len(part) <= 6000 for part in parts)
    assert "".join(parts) == transcript


@pytest.mark.parametrize("raw", [False, True])
@pytest.mark.parametrize("draft_kind", ["findings", "missing", "no_draft"])
async def test_source_transcript_is_only_filled_from_a_complete_original_read(raw, draft_kind):
    from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
        AllActiveGlobalScope, ResearchOpenRequest, SafeSearchCorrelation,
    )
    from app.agent.params.subagents.knowledge_researcher.finalize import delivery_page, verify_delivery
    from app.agent.params.subagents.knowledge_researcher.retrieval.evidence import EvidenceRead
    from app.agent.params.subagents.knowledge_researcher.state import ResearchRun

    document = member(index := library("source-transcript"))
    table = "| 等级 | 等级限制 |\n| --- | --- |\n| A | 8 kN |\n| B | 12 kN |"

    class Source(Authority):
        async def open_publication_snapshot(self, request):
            return snapshot((index,), (document,))

        async def read_chunks(self, context_id, request):
            result = await super().read_chunks(context_id, request)
            block = result.items[0].primary
            block.start, block.end, block.text = 0, len(table), table
            block.text_format = "markdown"
            return result

    run = ResearchRun(Source((document,)), ResearchOpenRequest(correlation=SafeSearchCorrelation(), scope=AllActiveGlobalScope(kind="all_active_global")))
    body = await run.evidence.read(EvidenceRead(raw=raw, targets=[{
        "canonical_revision_id": document.canonical_revision_id, "source_revision_id": document.source_revision_id,
        "chunk_id": uuid4(),
    }]))
    evidence_id = body["items"][0]["primary"]["evidence_id"]
    if draft_kind == "no_draft":
        run.stop_reason = "token_limit"
    if draft_kind != "findings":
        run.supporting_items[evidence_id] = {"table", "notes"}
    draft = None
    if draft_kind == "findings":
        draft = {"items": [{"item_id": key, "claim": "分级限制表。", "evidence_ids": [evidence_id]}
                            for key in ("table", "notes")]}
    elif draft_kind == "missing":
        draft = {"gaps": [{"item_id": key, "reason": "insufficient_evidence", "missing": "未核验所有数值"}
                          for key in ("table", "notes")]}
    result = await verify_delivery({
        "research_items": [{"item_id": key, "question": "完整转录", "deliverable": "source_text"}
                           for key in ("table", "notes")],
        "structured_response": draft,
    }, run)
    assert all(item.value is None for item in result.items)
    if raw:
        record, = result.source_texts
        assert record.text == table
        assert {item.source_text_id for item in result.items} == {record.id}
        seen: set[str] = set()
        packet = json.loads(result.model_input_json(seen_sources=seen))
        assert len(packet["source_texts"]) == 1
        assert {item["source_text_id"] for item in packet["items"]} == {packet["source_texts"][0]["id"]}
        page = delivery_page(result, ["notes"], 0)
        assert page is not None
        later = json.loads(page.model_input_json(seen_sources=seen))
        assert not later["source_texts"]
        assert later["items"][0]["source_text_id"] == packet["source_texts"][0]["id"]
        assert later["items"][0]["evidence_ids"] == packet["items"][0]["evidence_ids"]
    else:
        assert not result.source_texts
    if draft_kind == "missing":
        assert {gap.item_id for gap in result.gaps} == {"table", "notes"}
    expected = "complete" if raw and draft_kind == "findings" else "no_evidence" if not raw and draft_kind == "missing" else "partial"
    assert result.outcome == expected


def test_model_only_navigation_view_keeps_original_anchors_without_repeating_full_catalogs():
    from app.agent.params.subagents.knowledge_researcher.retrieval.model_view import investigation_messages

    anchors = [{
        "chunk_id": str(uuid4()), "canonical_revision_id": str(uuid4()), "source_revision_id": str(uuid4()),
        "locations": [{"kind": "page", "physicalPage": page, "region": [0, 0, 1, 1]}], "quote": "来源引文" * 300,
    } for page in range(9, 12) for _ in range(8)]
    record = {"id": str(uuid4()), "title": "章节 2.1", "text": "正文" * 1500, "sources": anchors}
    outline = ToolMessage(tool_call_id="outline", name="list_document_outline", content=json.dumps({
        "items": [{"kind": "page_index", "record": record}], "nextOffset": 20,
    }, ensure_ascii=False))
    hit = {"chunk_id": anchors[0]["chunk_id"], "canonical_revision_id": anchors[0]["canonical_revision_id"],
           "source_locations": anchors[0]["locations"], "excerpt": "候选引句", "score": 1}
    search = ToolMessage(tool_call_id="search", name="search_lexical", content=json.dumps([
        {"query": "表格", "hits": [hit]}, {"query": "标准", "hits": [hit, hit | {"excerpt": "不同的引句"}]},
    ], ensure_ascii=False))
    projected_outline, projected_search = map(lambda message: json.loads(message.content), investigation_messages([outline, search]))
    projected = projected_outline["items"][0]["record"]
    assert projected_outline["nextOffset"] == 20
    assert projected["physical_pages"] == {"first": 9, "last": 11}
    assert projected["sources"][0]["chunk_id"] == anchors[0]["chunk_id"]
    assert projected["source_count"] == len(anchors)
    assert len(json.dumps(projected_outline)) < len(outline.content) / 10
    assert json.loads(outline.content)["items"][0]["record"] == record
    assert projected_search[0]["hits"][0]["excerpt"] == "候选引句"
    assert projected_search[1]["hits"][0] == {"chunk_id": hit["chunk_id"], "score": 1}
    assert projected_search[1]["hits"][1]["excerpt"] == "不同的引句"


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


@pytest.mark.parametrize("behavior", ["complete", "limit", "budget_compose", "model_failure_compose", "forged", "many_locators"])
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
        yield EmptyRetrieval()

    observed = []

    class Child(Scripted):
        def _generate(self, messages, *args, **kwargs):
            observed[:] = [message.content for message in messages if isinstance(message, ToolMessage)]
            if behavior == "model_failure_compose" and self.i:
                raise ConnectionError("synthetic provider error")
            return super()._generate(messages, *args, **kwargs)

    class Composer:
        def with_structured_output(self, schema, *, include_raw):
            return self

        async def ainvoke(self, messages, config):
            evidence, = json.loads(messages[-1].content)["evidence"]
            assert evidence["text"] == "5 kN"
            return {"parsed": {"items": [{"item_id": "load", "claim": "已核验荷载为 5 kN。", "value": 5,
                                           "unit": "kN", "evidence_ids": [evidence["evidence_id"]]}]}}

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
    limited = behavior in {"limit", "budget_compose"}
    graph = build_knowledge_graph(child, source, KnowledgeResearchContext(thread_id=thread, logical_run_id=run),
                                  engine_factory=engine, limits=replace(LIMITS, rounds=1) if limited else LIMITS,
                                  audit_model=Composer() if behavior in {"budget_compose", "model_failure_compose"} else None)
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
    assert timing["rounds"] == (1 if limited else 2)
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
    if behavior in {"budget_compose", "model_failure_compose"}:
        assert timing["phases"]["final_answer"]["calls"] == 1
        assert delivered["items"][0]["value"] == 5
        assert delivered["citations"][0]["chunk_id"] == str(chunk)
    if behavior == "model_failure_compose":
        assert delivered["outcome"] == "partial"
        assert delivered["stop_reason"] == "model_unavailable"
        return
    if behavior == "forged":
        assert delivered["outcome"] == "no_evidence"
        assert not delivered["items"] and not delivered["citations"]
        assert delivered["gaps"][0]["reason"] == "insufficient_evidence"
        return
    if limited:
        assert delivered["outcome"] == "partial"
        assert delivered["stop_reason"] == "round_limit"
        if behavior == "budget_compose":
            assert delivered["items"][0]["value"] == 5
            assert delivered["items"][0]["unit"] == "kN"
        else:
            assert delivered["items"][0]["claim"] == "5 kN"
    else:
        assert delivered["outcome"] == "complete", (delivered, source.reads, observed)
        assert delivered["items"][0]["value"] == 5
    assert delivered["citations"][0]["evidence_id"] == evidence_id
    assert delivered["citations"][0]["quote"] == "5 kN"
    assert delivered["citations"][0]["locations"][0]["physicalPage"] == 4
    from app.agent.params.subagents.knowledge_researcher.schemas import KnowledgeDelivery

    model_view = json.loads(KnowledgeDelivery.model_validate(delivered).model_input_json())
    handle = f"E-{evidence_id[:16]}"
    assert model_view["items"][0]["evidence_ids"] == [handle]
    assert model_view["citations"][0]["evidence_id"] == handle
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
    result = await tool.coroutine(runtime=runtime, item_id="coefficient", queries=["系数"])
    assert result[0]["query"] == "系数"
    assert await tool.coroutine(runtime=runtime, queries=["系数"]) == {
        "status": "select_research_item", "items": ["site", "coefficient"],
    }
    result = await tool.coroutine(runtime=runtime, item_id="site", queries=["场地"])
    assert result[0]["query"] == "场地"
    read = tools["read_evidence"]
    target = {
        "canonical_revision_id": str(document.canonical_revision_id),
        "source_revision_id": str(document.source_revision_id),
        "chunk_id": str(uuid4()), "start": 5, "end": 9, "quote": "5 kN",
    }
    for item_id in ("coefficient", "site"):
        await read.coroutine(runtime=runtime, item_id=item_id, targets=[target])
    assert list(run.supporting_items.values()) == [{"coefficient", "site"}]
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


@pytest.mark.parametrize("requested_name, editions", [
    ("材料手册", ("材料手册.pdf",)),
    ("材料手册.pdf", ("材料手册（2025版）.pdf",)),
    ("材料手册.pdf", ("材料手册（2025版）.pdf", "材料手册（2022版）.pdf")),
])
async def test_table_caption_can_locate_published_text_without_a_matching_section_number(requested_name, editions):
    from app.agent.params.subagents.knowledge_researcher.contracts_generated import SafeSearchCorrelation
    from app.agent.params.subagents.knowledge_researcher.retrieval.artifact_tools import artifact_tools
    from app.agent.params.subagents.knowledge_researcher.retrieval.artifacts import ArtifactRetrieval
    from app.agent.params.subagents.knowledge_researcher.retrieval.evidence import EvidenceSession
    from app.agent.params.subagents.knowledge_researcher.retrieval.models import LocatedChunk, RetrievalResult

    index = library("table-location")
    expected, other = member(index), member(index)
    authority = Authority((expected, other))
    chunk = uuid4()

    async def current():
        return snapshot((index,), (expected, other))

    class Search:
        async def locate(self, selected, location):
            return RetrievalResult(query="", hits=())

        async def search(self, selected, request, mode, *, location):
            assert mode == "lexical"
            assert request.queries in (("表 2.7",), ("材料手册 表 2.7",))
            assert location.clause_number is None
            assert location.physical_pages.first == 4
            documents = [
                (other, "其他资料.pdf", uuid4(), "表 2.7 等级"),
                (expected, editions[0], uuid4(), "表 2.71 扩展"),
                (expected, editions[0], chunk, "材料说明。表 2.7 等级"),
            ]
            if len(editions) > 1:
                documents.append((other, editions[1], uuid4(), "表 2.7 等级"))
            return (RetrievalResult(query=request.queries[0], hits=tuple(LocatedChunk(
                excerpt=excerpt, point_id=uuid4(), chunk_id=source_chunk, document_name=name,
                document_id=source.document_id, knowledge_base_id=index.knowledge_base_id,
                canonical_revision_id=source.canonical_revision_id, source_revision_id=source.source_revision_id,
            ) for source, name, source_chunk, excerpt in documents if location.document_name in (None, name))),)

    tools = artifact_tools(ArtifactRetrieval(Search(), EvidenceSession(authority, current, SafeSearchCorrelation())))
    read = next(tool for tool in tools if tool.name == "read_evidence")
    result = await read.coroutine(locations=[{
        "document_name": requested_name, "section_title": "表2.7", "block_type": "table",
        "physical_pages": {"first": 4, "last": 4},
    }], raw=True)
    if len(editions) > 1:
        assert result["status"] == "location_unresolved"
        assert not authority.reads
        return
    assert result["status"] == "ok"
    target, = authority.reads[0][1].targets
    assert target.chunk_id == chunk
    assert target.source_revision_id == expected.source_revision_id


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


def test_mineru_tables_bind_merged_headers_row_units_and_caption_units():
    from app.agent.params.subagents.knowledge_researcher.tools.analysis import contains_value

    row_units = (
        '<table><tr><td rowspan="2" colspan="2">项目</td><td colspan="2">要求</td></tr>'
        '<tr><td>III</td><td>IV</td></tr>'
        '<tr><td rowspan="2">节子</td><td>集中节径比(%)</td><td>≤40</td><td>≤50</td></tr>'
        '<tr><td>宽面边节径比(%)</td><td>≤33</td><td>≤50</td></tr>'
        '<tr><td>其他</td><td>长度(mm)</td><td>≤6</td><td>≤7</td></tr></table>'
    )
    caption = (
        r'表 2.2 弹性模量和强度（ $\scriptstyle ( \mathbf { N } / \mathbf { m } \mathbf { m } ^ { 2 } )$'
        '\n\n<table><tr><td rowspan="2">等级</td><td colspan="2">弹性模量</td></tr>'
        '<tr><td>平均值</td><td>标准值</td></tr><tr><td>Id</td><td>14000</td><td>11500</td></tr></table>'
    )
    assert contains_value(row_units, 50, "%")
    assert contains_value(row_units, 7, "mm")
    assert not contains_value(row_units, 7, "%")
    assert not contains_value(row_units, 50, "mm")
    assert contains_value(caption, 11500, "N/mm²")
    assert not contains_value(caption, 11500, "kN/mm²")


@pytest.mark.parametrize("duplicate_row", [False, True])
async def test_numeric_table_citation_keeps_value_row_and_resolves_its_physical_page(duplicate_row):
    from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
        AllActiveGlobalScope, ChunkTableSpan, EvidenceLocator, PageLocation, ResearchOpenRequest, SafeSearchCorrelation,
    )
    from app.agent.params.subagents.knowledge_researcher.finalize import verify_delivery
    from app.agent.params.subagents.knowledge_researcher.retrieval.evidence import EvidenceRead
    from app.agent.params.subagents.knowledge_researcher.state import ResearchRun

    document = member(index := library("physical-source"))
    table = ("<table><tr><td>类别</td><td>年限(年)</td></tr>"
             "<tr><td>普通房屋和构筑物</td><td>50</td></tr></table>")
    topic = "房屋建筑的结构设计工作年限不应低于表2.2.2-1的规定"
    original = topic + "。其他章节" * 80 + "\n\n" + table + "\n\n其他规程" * 80
    locators = [EvidenceLocator(canonical_revision_id=document.canonical_revision_id, block_id=uuid4(),
                                location=PageLocation(kind="page", physical_page=page)) for page in (*range(16, 32), 13)]
    table_locators = (locators[-1], locators[0]) if duplicate_row else (locators[-1],)
    table_start = original.index(table)

    class Source(Authority):
        async def open_publication_snapshot(self, request):
            return snapshot((index,), (document,))

        async def read_chunks(self, context_id, request):
            response = await super().read_chunks(context_id, request)
            chunk = response.items[0].primary
            chunk.text, chunk.end, chunk.locators = original, len(original), locators
            chunk.source_locations = [locator.location for locator in locators]
            chunk.table_spans = [ChunkTableSpan(locator=locator, start=table_start, end=table_start + len(table))
                                 for locator in table_locators]
            return response

        async def read(self, context_id, request):
            pytest.fail("table location must arrive with the original chunk read")

    run = ResearchRun(Source((document,)), ResearchOpenRequest(correlation=SafeSearchCorrelation(),
        scope=AllActiveGlobalScope(kind="all_active_global")))
    result = await run.evidence.read(EvidenceRead(raw=True, targets=[{
        "canonical_revision_id": document.canonical_revision_id, "source_revision_id": document.source_revision_id,
        "chunk_id": uuid4(),
    }]))
    identifier = result["items"][0]["primary"]["evidence_id"]
    spans = result["items"][0]["primary"]["sourceTables"]
    assert {span["location"]["physicalPage"] for span in spans} == ({13, 16} if duplicate_row else {13})
    assert all(original[span["start"]:span["end"]] == table for span in spans)
    state = {"structured_response": {"items": [{"item_id": "lifespan", "claim": f"{topic}。普通房屋和构筑物为50年。",
                                                "value": 50, "unit": "年", "evidence_ids": [identifier]}]}}
    for _ in range(2):
        delivery = await verify_delivery(state, run)
        citation, = delivery.citations
        assert citation.quote and "<tr><td>普通房屋和构筑物</td><td>50</td></tr>" in citation.quote
        expected = tuple(locators) if duplicate_row else (locators[-1],)
        assert citation.locations == tuple(locator.location for locator in expected)
        assert citation.locators == expected


def test_coverage_review_only_removes_unrequested_gaps_on_verified_results():
    from types import SimpleNamespace

    from app.agent.params.subagents.knowledge_researcher.middleware import DeliveryReview, _remove_unrequested_gaps
    from app.agent.params.subagents.knowledge_researcher.schemas import EvidenceDraft, EvidenceGap, Finding, KnowledgeDelivery

    finding = Finding(item_id="limit", claim="上限为 50%", value=50, unit="%", evidence_ids=("a" * 64,))
    gaps = (
        EvidenceGap(item_id="limit", reason="insufficient_evidence", missing="委派追加的比值定义"),
        EvidenceGap(item_id="other", reason="insufficient_evidence", missing="未找到用户要求的另一项数值"),
    )
    draft = EvidenceDraft(items=(finding,), gaps=gaps)
    delivery = KnowledgeDelivery(outcome="partial", stop_reason="investigation_incomplete", items=draft.items, gaps=gaps)
    review = DeliveryReview(missing=(), unrequested_gap_ids=("limit", "other"))
    scoped = SimpleNamespace(user_request="查上限和另一项数值")

    assert _remove_unrequested_gaps(scoped, draft, delivery, review).gaps == gaps[1:]
    assert _remove_unrequested_gaps(scoped, draft, delivery, review.model_copy(update={"missing": ("缺少适用条件",)})) == draft
    assert _remove_unrequested_gaps(SimpleNamespace(user_request=""), draft, delivery, review) == draft


async def test_delivery_review_sees_complete_shared_original_and_each_consumer():
    import asyncio
    from contextlib import nullcontext
    from types import SimpleNamespace

    from app.agent.params.subagents.knowledge_researcher.middleware import DeliveryReview, _review_delivery
    from app.agent.params.subagents.knowledge_researcher.schemas import DeliveredSourceText, Finding, KnowledgeDelivery

    original = "表1\n<table><tr><td>10</td></tr></table>\n表2\n<table><tr><td>20</td></tr></table>"
    source = DeliveredSourceText(id="a" * 64, text=original)
    delivery = KnowledgeDelivery(outcome="complete", stop_reason="evidence_complete", source_texts=(source,), items=tuple(
        Finding(item_id=item, claim=item, evidence_ids=("b" * 64,), source_text_id=source.id) for item in ("table1", "table2")
    ))

    async def audit(messages, config):
        view = json.loads(messages[-1].text)
        packet = view["delivery"]
        assert packet["source_texts"] == [{"id": f"S-{'a' * 16}", "text": original}]
        assert [(item["item_id"], item["text_length"]) for item in packet["source_coverage"]] == [
            ("table1", len(original)), ("table2", len(original)),
        ]
        assert "evidence" not in view
        return {"parsed": DeliveryReview(missing=())}

    run = SimpleNamespace(
        audit_model=SimpleNamespace(with_structured_output=lambda *args, **kwargs: SimpleNamespace(ainvoke=audit)),
        delegation="交付两张表", assignment=lambda: {"user_request": "交付两张完整原表"},
        deadline=asyncio.get_running_loop().time() + 10, measure=lambda phase: nullcontext(), tokens=0,
    )
    assert not (await _review_delivery(run, delivery, evidence=({"evidence_id": "b" * 64, "text": original},))).missing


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
    from app.agent.params.subagents.knowledge_researcher.retrieval.model_view import investigation_messages

    original = {"evidence_id": "a" * 64, "text": "确切的引句", "sourceRevisionId": "rev",
                "sourceLocations": [{"kind": "page", "physicalPage": 39, "region": {"bbox": [1, 2, 3, 4]}}],
                "locators": [{"blockId": "original-block"}]}
    payload = {"status": "ok", "items": [{"primary": original, "neighbors": [original]}]}
    message = ToolMessage(name="read_visual", tool_call_id="read", content=json.dumps(payload),
                          artifact={"visuals": ["original-reference"]})
    projected, = investigation_messages([message])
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
