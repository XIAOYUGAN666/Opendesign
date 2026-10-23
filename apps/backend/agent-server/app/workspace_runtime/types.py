from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class _StrictRuntimeModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class WorkspaceRuntimeThreadMetadata(_StrictRuntimeModel):
    graph_id: Literal["agent"]
    workspace_id: UUID
    workspace_binding_version: int = Field(gt=0, strict=True)
    # LangGraph attaches the selected assistant to persisted Thread metadata
    # when it creates a run.  This framework-owned UUID is not part of the
    # mutable Workspace binding, but its known wire shape is accepted here so a
    # run can re-read its own public Thread resource.
    assistant_id: UUID | None = None
    # Auth owns graph-version admission. This reader must accept the version
    # Auth writes without becoming a second version policy or dropping strict
    # validation of unrelated metadata.
    graph_schema_version: str | None = None
    archived: bool | None = None
    title: str | None = None


class WorkspaceRuntimeThread(_StrictRuntimeModel):
    thread_id: UUID
    metadata: WorkspaceRuntimeThreadMetadata


class WorkspaceRuntimeBinding(_StrictRuntimeModel):
    workspace_id: UUID = Field(alias="workspaceId")
    workspace_binding_version: int = Field(alias="workspaceBindingVersion", gt=0, strict=True)
    workspace_status: Literal["active"] = Field(alias="workspaceStatus")
    binding_availability: Literal["available"] = Field(alias="bindingAvailability")
    sync_policy_version: int = Field(alias="syncPolicyVersion", gt=0, strict=True)


class WorkspaceDraftAbandonReceipt(_StrictRuntimeModel):
    schema_version: Literal[1] = Field(alias="schemaVersion")
    task_id: UUID = Field(alias="taskId")
    logical_run_id: UUID = Field(alias="logicalRunId")
    interrupt_id: str = Field(
        alias="interruptId", min_length=1, max_length=128, pattern=r"^[A-Za-z0-9._:-]+$"
    )
    overlay_version: int = Field(alias="overlayVersion", ge=1, strict=True)
    state: Literal["abandoned"]
    cleanup_complete: bool = Field(alias="cleanupComplete", strict=True)


@dataclass(frozen=True, slots=True)
class ResolvedWorkspaceRuntime:
    thread: WorkspaceRuntimeThread
    binding: WorkspaceRuntimeBinding


class WorkspaceRuntimeClientError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category
