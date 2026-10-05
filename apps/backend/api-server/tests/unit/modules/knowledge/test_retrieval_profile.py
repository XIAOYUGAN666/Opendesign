import pytest
from pydantic import ValidationError

from src.modules.knowledge.retrieval.profile import KnowledgeRetrievalProfileV1


def test_profile_is_server_owned_and_limits_are_finite() -> None:
    profile = KnowledgeRetrievalProfileV1()
    assert profile.version == "knowledge-retrieval-v1"
    assert profile.branch_candidate_limit > profile.final_candidate_limit > 0
    assert profile.visual_total_bytes >= profile.visual_item_bytes > 0
    assert profile.request_timeout_seconds > 0
    with pytest.raises(ValidationError):
        KnowledgeRetrievalProfileV1.model_validate({"branch_candidate_limit": 0})
    with pytest.raises(ValidationError):
        KnowledgeRetrievalProfileV1.model_validate({"final_candidate_limit": 100})
    with pytest.raises(ValidationError):
        KnowledgeRetrievalProfileV1.model_validate({"visual_item_bytes": 0})
    with pytest.raises(ValidationError):
        KnowledgeRetrievalProfileV1.model_validate({"request_timeout_seconds": 0})
    with pytest.raises(ValidationError):
        KnowledgeRetrievalProfileV1.model_validate({"mime_types": ["text/html"]})
    with pytest.raises(ValidationError):
        KnowledgeRetrievalProfileV1.model_validate({"modelOverride": "unsafe"})


def test_profile_cannot_be_mutated_per_request() -> None:
    profile = KnowledgeRetrievalProfileV1()
    with pytest.raises(ValidationError):
        profile.final_candidate_limit = 1
