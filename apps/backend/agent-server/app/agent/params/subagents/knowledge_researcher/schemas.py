from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.agent.params.subagents.knowledge_researcher.contracts_generated import EvidenceLocator


class KnowledgeDraft(BaseModel):
    """The model proposes findings and citations from the current research tools."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    answer: str = Field(min_length=1, max_length=6000)
    requirements: tuple[Annotated[str, Field(min_length=1, max_length=500)], ...] = Field(
        default=(), max_length=8
    )
    citations: tuple[EvidenceLocator, ...] = Field(default=(), max_length=24)
    gaps: tuple[Annotated[str, Field(min_length=1, max_length=500)], ...] = Field(
        default=(), max_length=12
    )
