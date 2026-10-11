from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel
from app.agent.params.subagents.knowledge_researcher.schemas import KnowledgeSource

VERIFIED_SOURCES_ARTIFACT_KEY = "verified_sources"


class ValidatedSource(KnowledgeSource):
    task_tool_call_id: str = Field(min_length=1, max_length=512)


class SourcePresentation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, alias_generator=to_camel, populate_by_name=True)
    schema_version: Literal[1] = 1
    source_message_id: str = Field(min_length=1, max_length=512)
    # The same source can have multiple real task/search provenance records.
    sources: tuple[ValidatedSource, ...]
