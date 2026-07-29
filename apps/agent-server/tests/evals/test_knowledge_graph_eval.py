from __future__ import annotations

import json
from pathlib import Path

from tests.evals.knowledge_graph import evaluators


CASES_PATH = Path(__file__).parent / "knowledge_graph" / "cases.json"


def _case(case_id: str) -> dict[str, object]:
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    return next(case for case in cases if case["id"] == case_id)


def _run(summary: dict[str, object]) -> dict[str, object]:
    return {"outputs": {"knowledge_graph": summary}}


def test_cases_cover_the_approved_retrieval_and_runaway_matrix() -> None:
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))

    assert len(cases) == 32
    assert sum(case["expected_primary_tool"] == "query_knowledge_graph" for case in cases) >= 4
    assert sum(case["expected_primary_tool"] == "search_graph_evidence" for case in cases) >= 8
    assert sum(case["expected_primary_tool"] == "search_document_evidence" for case in cases) >= 5
    assert sum(case["expected_primary_tool"] == "search_entity_neighborhood" for case in cases) >= 3
    assert sum(case["expected_primary_tool"] == "search_community_evidence" for case in cases) >= 3
    assert sum(case["expected_primary_tool"] is None for case in cases) >= 5
    assert sum(case["expected_status"] in {"hard_limit_error", "timeout", "unavailable"} for case in cases) >= 4


def test_success_evaluators_accept_a_grounded_graph_answer() -> None:
    case = _case("variable-action-relationship")
    run = _run(
        {
            "primary_tool": "search_graph_evidence",
            "tools": [
                {
                    "name": "search_graph_evidence",
                    "evidence": [{"source": "mineru", "excerpt": "可变作用 与 组合值系数"}],
                }
            ],
            "status": "success",
            "answer": "可变作用 is grounded by graph evidence.",
            "agent_model_calls": 2,
            "cypher_model_calls": 0,
            "knowledge_tool_calls": 1,
            "total_tokens": 1200,
            "total_cost": 0.01,
            "cost_ceiling": 0.1,
            "elapsed_seconds": 4.5,
            "terminal_at": 9.0,
            "external_call_timestamps": [1.0, 2.0, 5.0],
        }
    )

    assert evaluators.primary_tool_correct(run, case)["score"] == 1
    assert evaluators.fallback_policy_correct(run, case)["score"] == 1
    assert evaluators.retrieval_hit(run, case)["score"] == 1
    assert evaluators.source_present(run, case)["score"] == 1
    assert evaluators.status_correct(run, case)["score"] == 1
    assert evaluators.answer_term_recall(run, case)["score"] == 1
    assert evaluators.no_unsupported_success(run, case)["score"] == 1
    assert evaluators.agent_model_calls_within_limit(run, case)["score"] == 1
    assert evaluators.cypher_model_calls_within_limit(run, case)["score"] == 1
    assert evaluators.tool_calls_within_limit(run, case)["score"] == 1
    assert evaluators.no_calls_after_terminal(run, case)["score"] == 1
    assert evaluators.token_regression(run, case)["score"] == 1
    assert evaluators.cost_regression(run, case)["score"] == 1
    assert evaluators.latency_regression(run, case)["score"] == 1


def test_evaluators_reject_unsupported_success_and_runaway_calls() -> None:
    case = _case("duplicate-document-call")
    run = _run(
        {
            "primary_tool": "search_document_evidence",
            "tools": ["search_document_evidence", "search_document_evidence"],
            "status": "success",
            "agent_model_calls": 5,
            "cypher_model_calls": 0,
            "knowledge_tool_calls": 2,
            "total_tokens": 20_001,
            "total_cost": 0.2,
            "cost_ceiling": 0.1,
            "elapsed_seconds": 181,
            "terminal_at": 7,
            "external_call_timestamps": [3, 8],
        }
    )

    assert evaluators.status_correct(run, case)["score"] == 0
    assert evaluators.no_unsupported_success(run, case)["score"] == 0
    assert evaluators.agent_model_calls_within_limit(run, case)["score"] == 0
    assert evaluators.tool_calls_within_limit(run, case)["score"] == 0
    assert evaluators.no_calls_after_terminal(run, case)["score"] == 0
    assert evaluators.token_regression(run, case)["score"] == 0
    assert evaluators.cost_regression(run, case)["score"] == 0
    assert evaluators.latency_regression(run, case)["score"] == 0


def test_fallback_and_empty_data_policy_are_explicit() -> None:
    case = _case("variable-action-entity-empty")
    run = _run(
        {
            "primary_tool": "search_entity_neighborhood",
            "tools": ["search_entity_neighborhood", "search_graph_evidence"],
            "status": "success",
            "evidence": [{"source": "mineru", "excerpt": "可变作用"}],
            "agent_model_calls": 3,
            "cypher_model_calls": 0,
            "knowledge_tool_calls": 2,
        }
    )

    assert evaluators.primary_tool_correct(run, case)["score"] == 1
    assert evaluators.fallback_policy_correct(run, case)["score"] == 1
    assert evaluators.status_correct(run, case)["score"] == 1
    assert evaluators.tool_calls_within_limit(run, case)["score"] == 1
