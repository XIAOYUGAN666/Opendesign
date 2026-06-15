from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal

from pydantic import BaseModel, Field

SourceType = Literal["pdf", "url"]


class KnowledgeSourceImportRequest(BaseModel):
    sources: list[str] = Field(default_factory=list)
    category: str = "用户提供"


@dataclass(slots=True)
class KnowledgeSource:
    id: str
    type: SourceType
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
