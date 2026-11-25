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


def test_chunk_query_accepts_only_qualified_page_sizes() -> None:
    from src.modules.knowledge import schemas

    assert hasattr(schemas, "KnowledgeChunkQuery"), "chunk query contract is missing"
    assert schemas.KnowledgeChunkQuery().page_size == 20
    for size in (20, 50, 100, 150):
        assert schemas.KnowledgeChunkQuery(page_size=size).page_size == size
        assert schemas.KnowledgeChunkQuery.model_validate({"pageSize": str(size)}).page_size == size
    for size in (0, 10, 25, 151):
        with pytest.raises(ValidationError):
            schemas.KnowledgeChunkQuery(page_size=size)


def test_chunk_command_rejects_immutable_metadata() -> None:
    from src.modules.knowledge import schemas

    assert hasattr(schemas, "KnowledgeChunkPatch"), "chunk patch contract is missing"
    for forbidden in ("pointKind", "sourceLinks", "assetPath", "description", "title"):
        with pytest.raises(ValidationError):
            schemas.KnowledgeChunkPatch.model_validate(
                {"chunkId": str(uuid4()), "expectedRevision": 1, forbidden: "forged"}
            )


def test_image_only_chunk_content_has_no_invented_text() -> None:
    from src.modules.knowledge import schemas

    assert hasattr(schemas, "KnowledgeImageContent"), "typed image content is missing"
    content = schemas.KnowledgeImageContent(asset_ids=(uuid4(),))
    assert content.caption is None and content.recognized_text is None
    with pytest.raises(ValidationError):
        schemas.KnowledgeImageContent.model_validate({"assetIds": [], "description": "fake"})


def test_source_link_never_invents_coordinates() -> None:
    from src.modules.knowledge import schemas

    assert hasattr(schemas, "KnowledgeSourceLink"), "source link contract is missing"
    assert schemas.KnowledgeSourceLink(page_index=2).bbox is None
    with pytest.raises(ValidationError):
        schemas.KnowledgeSourceLink(page_index=2, bbox=(0, 0, 1, 1))


def test_code_content_preserves_indentation_and_trailing_newline() -> None:
    from src.modules.knowledge.schemas import KnowledgeCodeContent

    code = "    print('hello')\n"
    assert KnowledgeCodeContent(text=code).text == code


def test_text_content_preserves_actual_list_indentation() -> None:
    from src.modules.knowledge.schemas import KnowledgeTextContent

    text = "    - Nested item\n"
    assert KnowledgeTextContent(text=text).text == text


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
