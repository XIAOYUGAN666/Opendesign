from uuid import UUID

import pytest
from pydantic import ValidationError

from src.modules.knowledge.retrieval.contracts import ResearchOpenRequest
from src.modules.knowledge.retrieval.read_contracts import SearchHit, SearchRequest

BASE_A = UUID(int=1)
BASE_B = UUID(int=2)
CORRELATION = {"threadId": "thread-1", "runId": "run-1", "taskToolCallId": "task-1"}


def test_search_parameters_cannot_change_research_scope():
    for fields in (
        {"scope": {"kind": "all_active_global"}},
        {"topK": 100},
        {"branchNames": ["exact"]},
    ):
        with pytest.raises(ValidationError):
            SearchRequest.model_validate(
                {"queries": [{"text": "bridge"}], "correlation": CORRELATION, **fields}
            )


def test_query_is_trimmed_bounded_and_requires_evidence_target():
    request = SearchRequest.model_validate(
        {"queries": [{"text": "  bridge  "}], "correlation": CORRELATION}
    )
    assert request.queries[0].text == "bridge"
    for invalid in (" ", "x" * 1025):
        with pytest.raises(ValidationError):
            SearchRequest.model_validate(
                {"queries": [{"text": invalid}], "correlation": CORRELATION}
            )


def test_selected_scope_is_canonical_and_correlations_are_opaque():
    request = ResearchOpenRequest.model_validate(
        {
            "scope": {"kind": "selected", "knowledgeBaseIds": [BASE_B, BASE_A, BASE_B]},
            "correlation": CORRELATION,
        }
    )
    assert request.scope.knowledge_base_ids == (BASE_A, BASE_B)
    with pytest.raises(ValidationError):
        ResearchOpenRequest.model_validate(
            {
                "scope": {"kind": "all_active_global"},
                "correlation": {**CORRELATION, "threadId": "../../private"},
            }
        )


def test_search_hit_has_only_verified_visual_references():
    payload = {
        "locator": {
            "canonicalRevisionId": str(BASE_A),
            "blockId": str(BASE_B),
            "location": {"kind": "page", "physicalPage": 1},
        },
        "knowledgeBaseId": str(BASE_A),
        "documentId": str(BASE_B),
        "documentName": "synthetic",
        "kind": "image",
        "excerpt": "synthetic",
        "branches": ["visual_dense"],
        "queryIndices": [0],
    }
    assert SearchHit.model_validate(payload).locator.location.physical_page == 1
    with pytest.raises(ValidationError):
        SearchHit.model_validate({**payload, "dataBase64": "must-not-cross-wire"})
