from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class SourceType(StrEnum):
    FILE = "file"
    DIRECTORY = "directory"
    URL = "url"


class SourceStatus(StrEnum):
    PENDING = "pending"
    UPLOADING = "uploading"
    UPLOADED = "uploaded"
    PARSING = "parsing"
    INDEXED = "indexed"
    FAILED = "failed"
    DISABLED = "disabled"


class KnowledgeSourceImportRequest(BaseModel):
    sources: list[str] = Field(default_factory=list)
    category: str = "用户提供"


@dataclass(slots=True)
class KnowledgeSource:
    id: str
    type: str
    path_or_url: str
    title: str
    category: str
    enabled: bool = True
    status: str = "registered"
    content_hash: str = ""
    chunk_count: int = 0
    last_indexed_at: str | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class KnowledgeChunk:
    source_id: str
    page: int | None
    chunk_index: int
    text_hash: str
    citation: str
    content: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class IndexJob:
    id: str
    mode: str
    status: str
    progress: float
    started_at: str
    finished_at: str | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class KnowledgeConfig:
    chunk_size: int = 1000
    chunk_overlap: int = 150
    similarity_threshold: float = 0.2
    vector_weight: float = 0.3
    top_k: int = 8


@dataclass(slots=True)
class KnowledgeSourceCreate:
    source_type: SourceType
    uri: str
    display_name: str
    metadata: dict[str, Any] = field(default_factory=dict)
    size_bytes: int | None = None
    content_hash: str | None = None


@dataclass(slots=True)
class KnowledgeSourceRecord:
    id: str
    source_type: SourceType
    uri: str
    display_name: str
    enabled: bool
    status: SourceStatus
    metadata: dict[str, Any]
    size_bytes: int | None
    content_hash: str | None
    error_message: str | None
    error_detail: str | None
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["source_type"] = str(self.source_type)
        data["status"] = str(self.status)
        return data


@dataclass(slots=True)
class KnowledgeDocument:
    id: str
    source_id: str
    uri: str
    file_name: str
    mime_type: str
    content_hash: str
    size_bytes: int | None
    metadata: dict[str, Any]
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class KnowledgeChunkRecord:
    id: str
    document_id: str
    source_id: str
    chunk_index: int
    content: str
    content_hash: str
    metadata: dict[str, Any]
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class KnowledgeJob:
    id: str
    source_id: str | None
    job_type: str
    status: str
    progress: float
    started_at: str
    finished_at: str | None = None
    error_message: str | None = None
    error_detail: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class FtsHit:
    chunk_id: str
    source_id: str
    document_id: str
    keyword_score: float


@dataclass(slots=True)
class RetrievalHit:
    chunk_id: str
    source_id: str
    document_id: str
    content: str
    citation: str
    keyword_score: float
    vector_score: float
    combined_score: float
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class RetrievalResult:
    query: str
    hits: list[RetrievalHit]
