from uuid import UUID

import pytest
from pydantic import ValidationError

from app.agent.params.middleware.knowledge_citations.contract import (
    KnowledgeCitationV1,
    KnowledgeCitationsV1,
)


def test_citation_contract_is_strict_and_safe() -> None:
    citation = KnowledgeCitationV1(
        evidence_id="E1", knowledge_base_id=UUID(int=1), knowledge_base_name="KB",
        document_id=UUID(int=2), document_name="Doc", version_id=UUID(int=3),
        point_id=UUID(int=4), point_kind="text", page_index=0,
        excerpt="safe", retrieval_branches=("text_dense",), has_visual=False,
    )
    payload = KnowledgeCitationsV1(
        task_tool_call_id="task-1", snapshot_id="a" * 64, citations=(citation,)
    )
    wire = payload.model_dump(by_alias=True, mode="json")
    assert wire["schemaVersion"] == 1
    assert wire["taskToolCallId"] == "task-1"
    assert wire["citations"][0]["evidenceId"] == "E1"
    for forbidden in ("dataBase64", "vector", "assetPath", "url"):
        assert forbidden not in payload.model_dump_json(by_alias=True)
    with pytest.raises(ValidationError):
        KnowledgeCitationsV1.model_validate(wire | {"secret": "forbidden"})
