from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel


class ScopeWireModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, alias_generator=to_camel, populate_by_name=True
    )


class AllActiveGlobalScope(ScopeWireModel):
    kind: Literal["all_active_global"] = "all_active_global"


class SelectedScope(ScopeWireModel):
    kind: Literal["selected"] = "selected"
    knowledge_base_ids: tuple[UUID, ...]

    @field_validator("knowledge_base_ids")
    @classmethod
    def canonical_ids(cls, ids: tuple[UUID, ...]) -> tuple[UUID, ...]:
        return tuple(sorted(set(ids), key=lambda value: value.hex))


KnowledgeRetrievalScope = Annotated[
    AllActiveGlobalScope | SelectedScope, Field(discriminator="kind")
]


class KnowledgeResearchContext(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    scope: KnowledgeRetrievalScope = Field(default_factory=AllActiveGlobalScope)
    thread_id: UUID | None = None
    logical_run_id: UUID | None = None
    workspace_id: UUID | None = None
