from __future__ import annotations

from datetime import datetime
from pathlib import PurePosixPath
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator
from pydantic.alias_generators import to_camel

from src.modules.knowledge.enums import (
    DeletionState,
    DocumentState,
    IngestionStage,
    KnowledgeBaseState,
    KnowledgeErrorCategory,
    SourceKind,
    VersionPublishState,
)


class KnowledgeSchema(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid", str_strip_whitespace=True
    )


class KnowledgeBaseCreate(KnowledgeSchema):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)


class KnowledgeBasePatch(KnowledgeSchema):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    sort_order: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def require_change(self) -> KnowledgeBasePatch:
        if not self.model_fields_set:
            raise ValueError("knowledge base patch requires a change")
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("knowledge base name cannot be null")
        if "sort_order" in self.model_fields_set and self.sort_order is None:
            raise ValueError("knowledge base sort order cannot be null")
        return self


class UrlIngestionRequest(KnowledgeSchema):
    url: SecretStr = Field(min_length=1, max_length=2048, repr=False)


class EmptyKnowledgeCommand(KnowledgeSchema):
    pass


class KnowledgeBaseView(KnowledgeSchema):
    id: UUID
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    sort_order: int = Field(ge=0)
    state: KnowledgeBaseState
    document_count: int = Field(ge=0)
    processing_count: int = Field(ge=0)
    failed_count: int = Field(ge=0)
    created_at: datetime
    updated_at: datetime


class KnowledgeDocumentVersionView(KnowledgeSchema):
    id: UUID
    version_number: int = Field(gt=0)
    source_mime_type: str
    source_size_bytes: int = Field(ge=0)
    segmented: bool
    segment_count: int = Field(ge=0)
    block_count: int = Field(ge=0)
    chunk_count: int = Field(ge=0)
    point_count: int = Field(ge=0)
    publish_state: VersionPublishState
    created_at: datetime
    published_at: datetime | None


class KnowledgeDocumentView(KnowledgeSchema):
    id: UUID
    knowledge_base_id: UUID
    source_kind: SourceKind
    display_name: str = Field(min_length=1, max_length=255)
    display_url: str | None = Field(default=None, max_length=2048)
    current_version_id: UUID | None
    state: DocumentState
    created_at: datetime
    updated_at: datetime


class KnowledgeDocumentDetailView(KnowledgeDocumentView):
    versions: tuple[KnowledgeDocumentVersionView, ...]


class KnowledgeBaseDetailView(KnowledgeBaseView):
    documents: tuple[KnowledgeDocumentView, ...]


KnowledgeVersionView = KnowledgeDocumentVersionView


class KnowledgeIngestionView(KnowledgeSchema):
    id: UUID
    knowledge_base_id: UUID
    document_id: UUID | None
    source_kind: SourceKind
    display_name: str
    stage: IngestionStage
    progress: int = Field(ge=0, le=100)
    attempt: int = Field(ge=1)
    segment_count: int | None = Field(default=None, ge=0)
    confirmation_required: bool
    error_category: KnowledgeErrorCategory | None
    created_at: datetime
    updated_at: datetime


class KnowledgeIngestionPolicyView(KnowledgeSchema):
    accepted_extensions: tuple[str, ...]
    max_files_per_selection: Literal[20]
    max_local_source_bytes: int = Field(gt=0)
    provider_submission_bytes: int = Field(gt=0)
    provider_submission_pages: int = Field(gt=0)
    pdf_auto_segmentation: Literal[True]
    segment_confirmation_threshold: Literal[5]


class DeletionView(KnowledgeSchema):
    id: UUID
    knowledge_base_id: UUID
    document_id: UUID | None
    state: DeletionState
    error_category: KnowledgeErrorCategory | None
    created_at: datetime
    updated_at: datetime


class DeletionJournalSnapshot(KnowledgeSchema):
    target_version_ids: tuple[UUID, ...]
    artifact_roots: tuple[str, ...]

    @model_validator(mode="after")
    def require_safe_relative_artifact_roots(self) -> DeletionJournalSnapshot:
        for value in self.artifact_roots:
            path = PurePosixPath(value)
            if (
                not value
                or "\\" in value
                or path.is_absolute()
                or ":" in value
                or any(part in {"", ".", ".."} for part in path.parts)
            ):
                raise ValueError("artifact roots must be normalized relative POSIX paths")
        return self


class LocalFileSelection(KnowledgeSchema):
    ordinal: int = Field(ge=0, lt=20)
    selected_path: str = Field(min_length=1, max_length=32767, repr=False)


class LocalFileIngestionRequest(KnowledgeSchema):
    idempotency_key: UUID
    files: tuple[LocalFileSelection, ...] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def require_unique_ordered_ordinals(self) -> LocalFileIngestionRequest:
        ordinals = [item.ordinal for item in self.files]
        if len(ordinals) != len(set(ordinals)):
            raise ValueError("local file ordinals must be unique")
        if ordinals != sorted(ordinals):
            raise ValueError("local files must be supplied in ordinal order")
        return self
