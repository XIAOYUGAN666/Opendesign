import logging
from uuid import UUID

import pytest
from langchain_core.messages import ToolMessage

from app.agent.params.subagents.knowledge_researcher.middleware import (
    KnowledgeEvidenceValidationMiddleware,
    validate_research_result,
)
from app.agent.params.subagents.knowledge_researcher.registry import (
    KnowledgeToolArtifact,
)
from app.agent.params.subagents.knowledge_researcher.schemas import (
    KnowledgeResearchDraft,
    KnowledgeResearchResult,
    SafeEvidence,
)


def _evidence() -> SafeEvidence:
    return SafeEvidence(
        evidence_key="key1",
        knowledge_base_id=UUID(int=1),
        knowledge_base_name="KB",
        document_id=UUID(int=2),
        document_name="Doc",
        version_id=UUID(int=3),
        point_id=UUID(int=4),
        point_kind="text",
        page_index=0,
        excerpt="safe",
        retrieval_branches=("text_dense",),
    )


def _tool_message() -> ToolMessage:
    artifact = KnowledgeToolArtifact(snapshot_id="a" * 64, evidence=(_evidence(),))
    return ToolMessage(
        content="safe",
        name="search_knowledge",
        tool_call_id="call-1",
        artifact=artifact.model_dump(mode="json"),
    )


def _result(**changes: object) -> KnowledgeResearchResult:
    body: dict[str, object] = {
        "status": "success",
        "answer": "Answer [E1]",
        "cited_evidence_ids": ("E1",),
        "evidence": (_evidence(),),
        "limitations": (),
        "termination_reason": "completed",
        "snapshot_id": "a" * 64,
        "attempts": {"logical_searches": 1, "physical_searches": 1, "model_calls": 2},
        "elapsed_ms": 10,
    }
    return KnowledgeResearchResult.model_validate(body | changes)


def test_valid_result_is_normalized_from_tool_authority() -> None:
    validated = validate_research_result(_result(), [_tool_message()])
    assert validated.status == "success"
    assert validated.evidence == (_evidence(),)


def test_rewritten_query_may_return_same_point_through_another_branch() -> None:
    repeated = _evidence().model_copy(update={"retrieval_branches": ("text_sparse",)})
    second = ToolMessage(
        content="safe", name="search_knowledge", tool_call_id="call-2",
        artifact=KnowledgeToolArtifact(snapshot_id="a" * 64, evidence=(repeated,)).model_dump(mode="json"),
    )
    validated = validate_research_result(_result(), [_tool_message(), second])
    assert validated.status == "success"
    assert validated.evidence == (_result().evidence)


def test_repeated_valid_citation_occurrence_uses_one_first_appearance_id() -> None:
    validated = validate_research_result(
        _result(answer="Span [E1]. The same clause limits use [E1]."),
        [_tool_message()],
    )
    assert validated.status == "success"
    assert validated.cited_evidence_ids == ("E1",)


def test_child_pdf_page_claim_must_match_its_evidence_id() -> None:
    validated = validate_research_result(
        _result(answer="根据 PDF 第 54 页 [E1]，结论成立。"),
        [_tool_message()],
    )
    assert validated.status == "failed"
    assert validated.termination_reason == "invalid_evidence_result"


def test_invalid_page_claim_logs_only_safe_category(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING):
        validate_research_result(
            _result(answer="私有问题的 PDF 第 54 页 [E1] 支持结论。"),
            [_tool_message()],
        )
    assert "knowledge research validation failed category=page_claim" in caplog.text
    assert "私有问题" not in caplog.text
    assert "54" not in caplog.text


def test_model_can_omit_artifact_only_authority_fields_and_validator_rebuilds_them() -> (
    None
):
    draft = KnowledgeResearchResult.model_validate(
        {
            "status": "success",
            "answer": "Answer [E1]",
            "cited_evidence_ids": ["E1"],
            "limitations": [],
            "termination_reason": "completed",
        }
    )
    update = KnowledgeEvidenceValidationMiddleware().after_agent(
        {
            "messages": [_tool_message()],
            "structured_response": draft,
            "run_model_call_count": 2,
        },
        None,
    )
    assert update is not None
    normalized = update["structured_response"]
    assert normalized.status == "success"
    assert normalized.snapshot_id == "a" * 64
    assert normalized.evidence == (_evidence(),)
    assert normalized.attempts.model_calls == 2


def test_minimal_model_draft_is_promoted_to_exact_task_result() -> None:
    draft = KnowledgeResearchDraft(
        status="success",
        answer="Answer [E1]",
        cited_evidence_ids=("E1",),
        limitations=(),
        termination_reason="completed",
    )
    update = KnowledgeEvidenceValidationMiddleware().after_agent(
        {
            "messages": [_tool_message()],
            "structured_response": draft,
            "run_model_call_count": 2,
        },
        None,
    )
    assert update["structured_response"].status == "success"
    assert update["structured_response"].evidence == (_evidence(),)


def test_invented_or_missing_citations_fail_closed() -> None:
    for result in (
        _result(answer="Answer [E2]", cited_evidence_ids=("E2",)),
        _result(answer="Answer [E1]", cited_evidence_ids=()),
        _result(answer="Answer without citation"),
        _result(evidence=()),
    ):
        validated = validate_research_result(result, [_tool_message()])
        assert validated.status == "failed"
        assert validated.answer == "无法验证知识库证据，暂不提供结论。"
        assert validated.evidence == ()
        assert validated.termination_reason == "invalid_evidence_result"


def test_cross_snapshot_and_visual_claim_fail_closed() -> None:
    for result in (
        _result(snapshot_id="b" * 64),
        _result(answer="Image proves this [E1]", evidence=(_evidence(),)),
    ):
        validated = validate_research_result(result, [_tool_message()])
        assert validated.status == "failed"


def test_visual_metadata_alone_cannot_support_a_claim_about_image_contents() -> None:
    visual = _evidence().model_copy(
        update={"has_visual": True, "mime_type": "image/png"}
    )
    message = ToolMessage(
        content="safe",
        name="search_knowledge",
        tool_call_id="call-visual",
        artifact=KnowledgeToolArtifact(
            snapshot_id="a" * 64, evidence=(visual,)
        ).model_dump(mode="json"),
    )
    validated = validate_research_result(
        _result(answer="图片中的曲线峰值为 12 [E1]", evidence=(visual,)), [message]
    )
    assert validated.status == "failed"


def test_verified_ephemeral_model_delivery_can_ground_matching_visual_citation() -> (
    None
):
    visual = _evidence().model_copy(
        update={"has_visual": True, "mime_type": "image/png"}
    )
    message = ToolMessage(
        content="safe",
        name="search_knowledge",
        tool_call_id="call-visual",
        artifact=KnowledgeToolArtifact(
            snapshot_id="a" * 64, evidence=(visual,)
        ).model_dump(mode="json"),
    )
    validated = validate_research_result(
        _result(answer="图片中的曲线峰值为 12 [E1]", evidence=(visual,)),
        [message],
        inspected_visual_keys={"key1"},
    )
    assert validated.status == "success"


def test_terminal_hook_overwrites_unverified_structured_response() -> None:
    middleware = KnowledgeEvidenceValidationMiddleware()
    update = middleware.after_agent(
        {
            "messages": [_tool_message()],
            "structured_response": _result(
                answer="Invented [E2]", cited_evidence_ids=("E2",)
            ),
        },
        None,
    )
    assert update is not None
    assert update["structured_response"].status == "failed"


def test_missing_model_structure_is_distinct_from_model_reported_failure() -> None:
    update = KnowledgeEvidenceValidationMiddleware().after_agent(
        {"messages": [_tool_message()], "run_model_call_count": 2}, None
    )
    assert update["structured_response"].termination_reason == "invalid_evidence_result"


def test_terminal_result_logs_only_safe_status_and_counts(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO):
        KnowledgeEvidenceValidationMiddleware().after_agent(
            {
                "messages": [_tool_message()],
                "structured_response": _result(),
                "run_model_call_count": 2,
            },
            None,
        )
    assert (
        "knowledge research result status=success reason=completed searches=1 model_calls=2"
        in caplog.text
    )
    assert "Answer" not in caplog.text
    assert "key1" not in caplog.text


def test_model_failure_or_no_evidence_prose_is_never_a_terminal_answer() -> None:
    failed = _result(
        status="failed",
        answer="untrusted secret-like prose",
        cited_evidence_ids=(),
        evidence=(),
        termination_reason="model_claimed_failure",
    )
    no_evidence = _result(
        status="no_evidence",
        answer="untrusted unsupported claim",
        cited_evidence_ids=(),
        evidence=(),
        termination_reason="completed",
    )
    for result in (failed, no_evidence):
        validated = validate_research_result(result, [_tool_message()])
        assert "untrusted" not in validated.answer
        assert validated.evidence == ()


def test_terminal_hook_rebuilds_attempts_from_actual_tool_and_model_state() -> None:
    message = ToolMessage(
        content="safe",
        name="search_knowledge",
        tool_call_id="call-1",
        artifact=KnowledgeToolArtifact(
            snapshot_id="a" * 64, evidence=(_evidence(),), physical_attempts=2
        ).model_dump(mode="json"),
    )
    update = KnowledgeEvidenceValidationMiddleware().after_agent(
        {
            "messages": [message],
            "structured_response": _result(
                attempts={
                    "logical_searches": 0,
                    "physical_searches": 0,
                    "model_calls": 0,
                },
                elapsed_ms=0,
            ),
            "run_model_call_count": 2,
        },
        None,
    )
    assert update is not None
    result = update["structured_response"]
    assert result.attempts.logical_searches == 1
    assert result.attempts.physical_searches == 2
    assert result.attempts.model_calls == 2
