from __future__ import annotations

from pydantic import BaseModel, Field


class ImportPathsRequest(BaseModel):
    paths: list[str] = Field(default_factory=list)
    parse_now: bool = False


class DirectoryCreateRequest(BaseModel):
    path: str
    parse_now: bool = False


class UrlCreateRequest(BaseModel):
    urls: list[str] = Field(default_factory=list)
    parse_now: bool = False


class ToggleSourceRequest(BaseModel):
    enabled: bool


class RetrievalTestRequest(BaseModel):
    query: str
    similarity_threshold: float | None = None
    vector_weight: float | None = None
    top_k: int | None = None
    source_ids: list[str] | None = None


class KnowledgeConfigRequest(BaseModel):
    chunk_size: int = Field(default=1000, ge=100, le=10000)
    chunk_overlap: int = Field(default=150, ge=0, le=5000)
    similarity_threshold: float = Field(default=0.2, ge=0.0, le=1.0)
    vector_weight: float = Field(default=0.3, ge=0.0, le=1.0)
    top_k: int = Field(default=8, ge=1, le=50)
