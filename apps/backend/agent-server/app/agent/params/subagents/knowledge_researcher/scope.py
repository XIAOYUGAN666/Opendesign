from __future__ import annotations

from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    AllActiveGlobalScope,
    SelectedScope,
)


class KnowledgeResearchContext(BaseModel):
    """Trusted runtime parameters for the knowledge task."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    scope: Annotated[AllActiveGlobalScope | SelectedScope, Field(discriminator="kind")] = Field(
        default_factory=lambda: AllActiveGlobalScope(kind="all_active_global")
    )
    thread_id: UUID | None = None
    logical_run_id: UUID | None = None
    workspace_id: UUID | None = None
