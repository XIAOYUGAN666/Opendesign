from uuid import UUID

import pytest
from pydantic import ValidationError

from src.modules.knowledge.retrieval.contracts import (
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    SafeEvidence,
    VisualPart,
)

BASE_A = "00000000-0000-0000-0000-000000000001"
BASE_B = "00000000-0000-0000-0000-000000000002"


def test_scope_is_required_and_model_cannot_override_search_parameters() -> None:
    with pytest.raises(ValidationError):
        KnowledgeSearchRequest.model_validate({"query": "bridge"})
    with pytest.raises(ValidationError):
        KnowledgeSearchRequest.model_validate(
            {"query": "bridge", "scope": {"kind": "all_active_global"}, "topK": 100}
        )


def test_query_is_trimmed_bounded_and_nonempty() -> None:
    request = KnowledgeSearchRequest.model_validate(
        {"query": "  bridge  ", "scope": {"kind": "all_active_global"}}
    )
    assert request.query == "bridge"
    for invalid_query in (" ", "x" * 1025):
        with pytest.raises(ValidationError):
            KnowledgeSearchRequest.model_validate(
                {"query": invalid_query, "scope": {"kind": "all_active_global"}}
            )


def test_selected_scope_is_sorted_deduplicated_and_empty_is_explicit() -> None:
    request = KnowledgeSearchRequest.model_validate(
        {
            "query": "bridge",
            "scope": {"kind": "selected", "knowledgeBaseIds": [BASE_B, BASE_A, BASE_B]},
        }
    )
    assert request.scope.knowledge_base_ids == (UUID(BASE_A), UUID(BASE_B))
    assert request.model_dump(by_alias=True)["scope"]["knowledgeBaseIds"] == (
        UUID(BASE_A),
        UUID(BASE_B),
    )
    empty = KnowledgeSearchRequest.model_validate(
        {"query": "bridge", "scope": {"kind": "selected", "knowledgeBaseIds": []}}
    )
    assert empty.scope.knowledge_base_ids == ()
    with pytest.raises(ValidationError):
        KnowledgeSearchRequest.model_validate({"query": "bridge", "scope": {"kind": "selected"}})


def test_snapshot_and_correlation_are_safe_opaque_identifiers() -> None:
    request = KnowledgeSearchRequest.model_validate(
        {
            "query": "bridge",
            "scope": {"kind": "all_active_global"},
            "expectedSnapshotId": "a" * 64,
            "correlation": {"threadId": "thread-123", "runId": "run-123"},
        }
    )
    assert request.expected_snapshot_id == "a" * 64
    for bad_snapshot in ("/private/path", "short", "g" * 64):
        with pytest.raises(ValidationError):
            KnowledgeSearchRequest.model_validate(
                {
                    "query": "bridge",
                    "scope": {"kind": "all_active_global"},
                    "expectedSnapshotId": bad_snapshot,
                }
            )
    with pytest.raises(ValidationError):
        KnowledgeSearchRequest.model_validate(
            {
                "query": "bridge",
                "scope": {"kind": "all_active_global"},
                "correlation": {"threadId": "../../secret"},
            }
        )


def test_visual_bytes_are_separate_from_safe_evidence() -> None:
    safe = SafeEvidence.model_validate(
        {
            "evidenceKey": "e1",
            "knowledgeBaseId": BASE_A,
            "knowledgeBaseName": "synthetic",
            "documentId": BASE_B,
            "documentName": "synthetic document",
            "versionId": BASE_A,
            "pointId": BASE_B,
            "pointKind": "image",
            "pageIndex": 0,
            "excerpt": "synthetic excerpt",
            "hasVisual": True,
            "retrievalBranches": ["multimodal_dense"],
        }
    )
    with pytest.raises(ValidationError):
        SafeEvidence.model_validate({**safe.model_dump(by_alias=True), "dataBase64": "secret"})
    visual = VisualPart.model_validate(
        {"evidenceKey": "e1", "mimeType": "image/png", "dataBase64": "cGl4ZWw="}
    )
    response = KnowledgeSearchResponse.model_validate(
        {
            "status": "success",
            "snapshotId": "a" * 64,
            "resolvedKnowledgeBaseIds": [BASE_A],
            "evidence": [safe.model_dump(by_alias=True)],
            "visualParts": [visual.model_dump(by_alias=True)],
            "limitations": [],
            "diagnostics": {
                "candidateCount": 1,
                "returnedCount": 1,
                "snapshotAttemptCount": 1,
            },
        }
    )
    assert "dataBase64" not in response.evidence[0].model_dump_json(by_alias=True)
