from uuid import UUID

import pytest
from langchain.tools import ToolRuntime
from langchain_core.messages import ToolMessage
from pydantic import ValidationError

from app.agent.params.subagents.knowledge_researcher.schemas import (
    KnowledgeResearchDraft, KnowledgeSearchArtifact, KnowledgeSource,
    source_id_for,
)
from app.agent.params.subagents.knowledge_researcher.middleware import validate_research_result
from app.agent.params.subagents.knowledge_researcher.tools import create_search_knowledge_tool
from app.agent.params.subagents.knowledge_researcher.scope import KnowledgeResearchContext
from tests.agent.test_knowledge_researcher_tool import FakeClient


def source(snapshot="a" * 64, key="key1", search="search-1", **changes):
    return KnowledgeSource(
        source_id=source_id_for(snapshot, key), snapshot_id=snapshot,
        search_tool_call_id=search, evidence_key=key,
        knowledge_base_id=UUID(int=1), knowledge_base_name="KB",
        document_id=UUID(int=2), document_name="Doc", version_id=UUID(int=3),
        point_id=UUID(int=4), point_kind="text", page_index=0, excerpt="safe",
        **changes,
    )


def message(*sources, snapshot="a" * 64, search="search-1", **changes):
    return ToolMessage(content="safe", name="search_knowledge", tool_call_id=search,
        artifact=KnowledgeSearchArtifact(snapshot_id=snapshot, sources=sources,
                                         **changes).model_dump(mode="json"))


def draft(summary=None, cited=None, limitations=()):
    key = source_id_for("a" * 64, "key1")
    return KnowledgeResearchDraft(summary=summary or f"Answer [{key}]",
                                 cited_source_ids=(key,) if cited is None else cited,
                                 limitations=limitations)


def test_source_identity_is_stable_and_snapshot_qualified():
    assert source_id_for("a" * 64, "key1") == "a" * 64 + ":key1"
    assert source_id_for("a" * 64, "key1") != source_id_for("b" * 64, "key1")
    with pytest.raises(ValidationError):
        source().model_copy(update={"source_id": "wrong"}).__class__.model_validate(
            source().model_dump() | {"source_id": "wrong"})


def test_only_minimal_draft_is_model_owned():
    assert set(KnowledgeResearchDraft.model_fields) == {"summary", "cited_source_ids", "limitations"}
    with pytest.raises(ValidationError):
        KnowledgeResearchDraft.model_validate(draft().model_dump() | {"sources": []})
    result = validate_research_result(draft(), [message(source())])
    assert result.outcome == "answered"
    assert result.sources == (source(),)
    assert set(result.model_dump()) == {"outcome", "summary", "cited_source_ids", "sources", "limitations"}


@pytest.mark.asyncio
async def test_model_content_contains_every_reference_key_and_safe_excerpt():
    client = FakeClient()
    tool, _ = create_search_knowledge_tool(client=client, context=KnowledgeResearchContext())
    runtime = ToolRuntime(state={"messages": []}, context=None, config={},
        stream_writer=lambda _: None, tool_call_id="search-1", store=None)
    content, artifact = await tool.coroutine(query="question", runtime=runtime)
    assert f'[{source_id_for("a" * 64, "key1")}]' in content
    assert "known" in content
    assert artifact.sources[0].search_tool_call_id == "search-1"
    assert "dataBase64" not in artifact.model_dump_json()
    assert "[E1]" not in content


def test_repeated_search_keeps_identity_without_reassigning_local_numbers():
    first = source()
    second = first.model_copy(update={"search_tool_call_id": "search-2",
                                      "retrieval_branches": ("text_sparse",)})
    result = validate_research_result(draft(), [message(first), message(second, search="search-2")])
    assert result.outcome == "answered"
    assert result.sources == (first,)


@pytest.mark.parametrize("summary,cited", [
    ("Uncited claim", ()),
    ("Unknown [" + "b" * 64 + ":key1]", ("b" * 64 + ":key1",)),
    ("PDF 第 54 页 [" + "a" * 64 + ":key1]", ("a" * 64 + ":key1",)),
    ("图片显示曲线 [" + "a" * 64 + ":key1]", ("a" * 64 + ":key1",)),
])
def test_invalid_claims_fail_without_model_prose(summary, cited):
    result = validate_research_result(draft(summary, cited), [message(source())])
    assert result.outcome == "failed"
    assert result.sources == () and result.cited_source_ids == ()
    assert summary not in result.summary


def test_no_evidence_is_normal_business_result_but_service_failure_is_failed():
    empty = draft("unsupported private prose", ())
    result = validate_research_result(empty, [message()])
    assert result.outcome == "no_evidence"
    assert "unsupported" not in result.summary
    failed = ToolMessage(content="safe failure", name="search_knowledge",
                         tool_call_id="failed", status="error")
    assert validate_research_result(empty, [failed]).outcome == "failed"


def test_partial_failure_keeps_verified_evidence_and_safe_limitation():
    failed = ToolMessage(content="safe", name="search_knowledge",
                         tool_call_id="failed", status="error")
    result = validate_research_result(draft(), [message(source()), failed])
    assert result.outcome == "answered"
    assert result.sources == (source(),) and result.limitations


def test_one_child_rejects_mixed_snapshot_and_changed_real_source():
    for second in (message(source("b" * 64), snapshot="b" * 64),
                   message(source().model_copy(update={"page_index": 4}))):
        assert validate_research_result(draft(), [message(source()), second]).outcome == "failed"
