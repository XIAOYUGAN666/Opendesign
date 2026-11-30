import pytest

from src.modules.knowledge.exceptions import KnowledgeSearchFailure


@pytest.mark.parametrize(
    ("code", "status", "retryable"),
    [
        ("knowledge_scope_invalid", 422, False),
        ("knowledge_scope_empty", 422, False),
        ("snapshot_unstable", 409, False),
        ("embedding_unavailable", 503, True),
        ("qdrant_unavailable", 503, True),
        ("qdrant_schema_mismatch", 409, False),
        ("artifact_unavailable", 503, True),
        ("invalid_visual_asset", 422, False),
        ("request_timeout", 504, True),
        ("internal_failure", 500, True),
    ],
)
def test_retrieval_failure_is_safe_and_typed(code: str, status: int, retryable: bool) -> None:
    error = KnowledgeSearchFailure(code)
    assert error.category == "KNOWLEDGE_SEARCH_FAILED"
    assert error.status_code == status
    assert error.retryable is retryable
    assert error.details == {"code": code}
    assert "secret" not in repr(error)


def test_retrieval_failure_rejects_unknown_code() -> None:
    with pytest.raises(ValueError):
        KnowledgeSearchFailure("secret/provider/body")
