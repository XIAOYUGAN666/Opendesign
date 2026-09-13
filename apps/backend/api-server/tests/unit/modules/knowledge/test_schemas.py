from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from src.modules.knowledge.enums import IngestionStage, KnowledgeBaseState, SourceKind
from src.modules.knowledge.schemas import (
    DeletionJournalSnapshot,
    EmptyKnowledgeCommand,
    KnowledgeBaseCreate,
    KnowledgeBasePatch,
    KnowledgeBaseView,
    KnowledgeIngestionView,
    UrlIngestionRequest,
)


def test_knowledge_base_inputs_trim_and_serialize_camel_case() -> None:
    request = KnowledgeBaseCreate(name="  Design codes  ", description="  Notes  ")
    assert request.name == "Design codes"
    assert request.description == "Notes"
    assert request.model_dump(by_alias=True) == {
        "name": "Design codes",
        "description": "Notes",
    }

    patch = KnowledgeBasePatch(sort_order=3)
    assert patch.model_dump(by_alias=True, exclude_unset=True) == {"sortOrder": 3}


@pytest.mark.parametrize("name", ["", "   ", "x" * 121])
def test_knowledge_base_name_bounds_fail_closed(name: str) -> None:
    with pytest.raises(ValidationError):
        KnowledgeBaseCreate(name=name)


def test_knowledge_base_description_and_extra_fields_fail_closed() -> None:
    with pytest.raises(ValidationError):
        KnowledgeBaseCreate(name="Valid", description="x" * 1001)
    with pytest.raises(ValidationError):
        KnowledgeBaseCreate.model_validate({"name": "Valid", "privatePath": "D:/secret"})


def test_patch_requires_one_non_null_change() -> None:
    with pytest.raises(ValidationError):
        KnowledgeBasePatch()
    with pytest.raises(ValidationError):
        KnowledgeBasePatch.model_validate({"name": None})


def test_url_and_empty_command_bodies_are_exact() -> None:
    request = UrlIngestionRequest(url="https://example.com/doc.pdf")
    assert request.model_fields_set == {"url"}
    assert request.url.get_secret_value() == "https://example.com/doc.pdf"
    assert "example.com" not in repr(request)
    with pytest.raises(ValidationError):
        UrlIngestionRequest.model_validate(
            {"url": "https://example.com/doc.pdf", "headers": {"Authorization": "secret"}}
        )
    assert EmptyKnowledgeCommand.model_validate({}).model_dump() == {}
    with pytest.raises(ValidationError):
        EmptyKnowledgeCommand.model_validate({"retry": True})


def test_public_views_reject_private_provider_and_artifact_fields() -> None:
    now = datetime.now(UTC)
    base_payload = {
        "id": uuid4(),
        "name": "Codes",
        "description": None,
        "sortOrder": 0,
        "state": KnowledgeBaseState.ACTIVE,
        "documentCount": 0,
        "processingCount": 0,
        "failedCount": 0,
        "createdAt": now,
        "updatedAt": now,
    }
    assert KnowledgeBaseView.model_validate(base_payload).model_dump(by_alias=True) == base_payload
    for forbidden in (
        "fullSourceUrlPrivate",
        "artifactRoot",
        "providerRequestIds",
        "providerModels",
        "qdrantPayload",
    ):
        with pytest.raises(ValidationError):
            KnowledgeBaseView.model_validate({**base_payload, forbidden: "private"})


def test_ingestion_view_is_safe_and_camel_case() -> None:
    now = datetime.now(UTC)
    payload = {
        "id": uuid4(),
        "knowledgeBaseId": uuid4(),
        "documentId": None,
        "sourceKind": SourceKind.LOCAL_FILE,
        "displayName": "code.pdf",
        "stage": IngestionStage.ACCEPTED,
        "progress": 0,
        "attempt": 1,
        "segmentCount": None,
        "confirmationRequired": False,
        "errorCategory": None,
        "createdAt": now,
        "updatedAt": now,
    }
    view = KnowledgeIngestionView.model_validate(payload)
    assert view.model_dump(by_alias=True) == payload
    with pytest.raises(ValidationError):
        KnowledgeIngestionView.model_validate({**payload, "fullSourceUrlPrivate": "secret"})


def test_deletion_journal_snapshot_validates_uuid_and_relative_artifact_roots() -> None:
    version_id = uuid4()
    snapshot = DeletionJournalSnapshot(
        target_version_ids=(version_id,), artifact_roots=("bases/base/documents/doc",)
    )
    assert snapshot.target_version_ids == (version_id,)
    for unsafe in ("/absolute", "D:/private", "../escape", "base/../escape", "base\\doc"):
        with pytest.raises(ValidationError):
            DeletionJournalSnapshot(target_version_ids=(version_id,), artifact_roots=(unsafe,))
