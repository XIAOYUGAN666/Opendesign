from __future__ import annotations

from pydantic import BaseModel, Field


class ThreadCapabilityRequest(BaseModel):
    web_search_enabled: bool = False
    dlubal_knowledge_enabled: bool = False


class KnowledgeSourceImportRequest(BaseModel):
    sources: list[str] = Field(default_factory=list)
    category: str = "用户提供"


class AttachmentRenameRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=255)
