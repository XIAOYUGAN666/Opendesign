import pytest
from pydantic import ValidationError
from app.agent.params.middleware.knowledge_citations.contract import SourcePresentation, ValidatedSource
from tests.agent.test_knowledge_source_boundary import source


def test_source_wire_tracks_real_final_and_parent_child_identities():
    item = ValidatedSource(**source().model_dump(), task_tool_call_id="parent-task")
    wire = SourcePresentation(source_message_id="final-ai", sources=(item,)).model_dump(by_alias=True, mode="json")
    assert wire["sourceMessageId"] == "final-ai"
    assert wire["sources"][0]["taskToolCallId"] == "parent-task"
    assert wire["sources"][0]["searchToolCallId"] == "search-1"
    assert wire["sources"][0]["sourceId"] == source().source_id
    assert "transcript" not in str(wire) and "status" not in str(wire)


def test_source_wire_rejects_extra_private_payload_or_missing_real_identity():
    with pytest.raises(ValidationError):
        SourcePresentation.model_validate({"sourceMessageId": "final", "sources": [], "imageBytes": "secret"})
    with pytest.raises(ValidationError):
        ValidatedSource.model_validate(source().model_dump())
