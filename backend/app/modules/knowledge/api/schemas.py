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

