from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class _StrictRuntimeModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class ProjectRuntimeThreadMetadata(_StrictRuntimeModel):
    graph_id: Literal["agent"]
    project_id: UUID
    workspace_binding_version: int = Field(gt=0, strict=True)
    # LangGraph attaches the selected assistant to persisted Thread metadata
    # when it creates a run.  This framework-owned UUID is not part of the
    # mutable Project binding, but its known wire shape is accepted here so a
    # run can re-read its own public Thread resource.
    assistant_id: UUID | None = None
    archived: bool | None = None
    title: str | None = None


class ProjectRuntimeThread(_StrictRuntimeModel):
    thread_id: UUID
    metadata: ProjectRuntimeThreadMetadata


class ProjectRuntimeBinding(_StrictRuntimeModel):
    project_id: UUID = Field(alias="projectId")
    workspace_binding_version: int = Field(alias="workspaceBindingVersion", gt=0, strict=True)
    project_status: Literal["active"] = Field(alias="projectStatus")
    binding_availability: Literal["available"] = Field(alias="bindingAvailability")
    sync_policy_version: int = Field(alias="syncPolicyVersion", gt=0, strict=True)


@dataclass(frozen=True, slots=True)
class ResolvedProjectRuntime:
    thread: ProjectRuntimeThread
    binding: ProjectRuntimeBinding


class ProjectRuntimeClientError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category
