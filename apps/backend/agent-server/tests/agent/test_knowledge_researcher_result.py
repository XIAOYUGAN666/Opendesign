import logging
import time

import pytest
from langchain_core.messages import ToolMessage
from tests.agent.test_knowledge_source_boundary import source, message, draft
from app.agent.params.subagents.knowledge_researcher.middleware import (
    KnowledgeEvidenceValidationMiddleware, validate_research_result,
)


def test_actual_structured_response_is_replaced_by_safe_business_result():
    update = KnowledgeEvidenceValidationMiddleware().after_agent({
        "messages": [message(source())], "structured_response": draft(),
        "run_model_call_count": 2,
    }, None)
    result = update["structured_response"]
    assert result.outcome == "answered" and result.sources == (source(),)
    assert "attempts" not in result.model_dump()
    assert set(update) == {"structured_response"}


def test_missing_model_structure_is_failed_not_an_unsupported_answer():
    update = KnowledgeEvidenceValidationMiddleware().after_agent({
        "messages": [message(source())], "run_model_call_count": 2,
    }, None)
    assert update["structured_response"].outcome == "failed"


@pytest.mark.parametrize("changes", [
    {"run_model_call_count": 5}, {"run_model_call_count": "2"},
    {"knowledge_deadline": time.time() - 1},
])
def test_backend_budget_remains_authoritative_and_not_part_of_result(changes):
    state = {"messages": [message(source())], "structured_response": draft(),
             "run_model_call_count": 2} | changes
    assert KnowledgeEvidenceValidationMiddleware().after_agent(state, None)["structured_response"].outcome == "failed"


def test_actual_search_budget_includes_failed_searches():
    messages = [message(source())] + [ToolMessage(content="safe", name="search_knowledge",
        tool_call_id=f"failed-{i}", status="error") for i in range(3)]
    result = KnowledgeEvidenceValidationMiddleware().after_agent({
        "messages": messages, "structured_response": draft(), "run_model_call_count": 2,
    }, None)["structured_response"]
    assert result.outcome == "failed"


def test_repeated_citations_keep_one_source_id_in_first_appearance_order():
    item = source()
    result = validate_research_result(draft(f"Answer [{item.source_id}]. Again [{item.source_id}]"), [message(item)])
    assert result.outcome == "answered" and result.cited_source_ids == (item.source_id,)


def test_actual_ephemeral_visual_delivery_is_required_for_visual_claim():
    item = source(has_visual=True, mime_type="image/png")
    candidate = draft(f"图片中的曲线峰值为 12 [{item.source_id}]")
    assert validate_research_result(candidate, [message(item)]).outcome == "failed"
    assert validate_research_result(candidate, [message(item)], inspected_visual_keys={"key1"}).outcome == "answered"


def test_safe_logs_do_not_contain_candidate_prose_or_source_key(caplog):
    with caplog.at_level(logging.WARNING):
        result = validate_research_result(draft("私有问题的 PDF 第 54 页 [" + source().source_id + "]"), [message(source())])
    assert result.outcome == "failed"
    assert "category=page_claim" in caplog.text
    assert "私有问题" not in caplog.text and "key1" not in caplog.text


def test_terminal_result_logs_only_business_outcome_and_backend_counts(caplog):
    with caplog.at_level(logging.INFO):
        KnowledgeEvidenceValidationMiddleware().after_agent({
            "messages": [message(source())], "structured_response": draft(), "run_model_call_count": 2,
        }, None)
    assert "outcome=answered searches=1 model_calls=2" in caplog.text
    assert "Answer" not in caplog.text and "key1" not in caplog.text
