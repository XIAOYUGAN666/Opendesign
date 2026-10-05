from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel

from src.modules.workspaces.enums import WorkspaceBindingStatus, WorkspaceKind, WorkspaceStatus


class WorkspaceSchema(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
        str_strip_whitespace=True,
    )


class WorkspaceCreate(WorkspaceSchema):
    kind: WorkspaceKind
    name: str | None = Field(default=None, min_length=1, max_length=120)
    workspace_intent_id: UUID | None = None

    @model_validator(mode="after")
    def validate_kind_and_workspace_intent(self) -> WorkspaceCreate:
        if self.kind is WorkspaceKind.MANAGED:
            if self.name is None or self.workspace_intent_id is not None:
                raise ValueError("managed workspace requires a name and no workspace intent")
        elif self.workspace_intent_id is None:
            raise ValueError("linked workspace requires a workspace intent")
        return self


class WorkspacePatch(WorkspaceSchema):
    is_listed: bool | None = Field(default=None, strict=True)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    sort_order: int | None = Field(default=None, ge=0)
    archive: Literal[True] | None = None

    @model_validator(mode="after")
    def validate_requested_change(self) -> WorkspacePatch:
        if not self.model_fields_set:
            raise ValueError("workspace patch requires a change")
        if "is_listed" in self.model_fields_set and self.is_listed is None:
            raise ValueError("workspace listing visibility cannot be null")
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("workspace name cannot be null")
        if "sort_order" in self.model_fields_set and self.sort_order is None:
            raise ValueError("workspace sort order cannot be null")
        if self.archive is True and (
            self.name is not None or self.sort_order is not None or self.is_listed is not None
        ):
            raise ValueError("archive cannot be combined with another change")
        return self


class WorkspaceFolderIntentCreate(WorkspaceSchema):
    selected_path: str = Field(min_length=1, max_length=32767)


class WorkspaceRelink(WorkspaceSchema):
    workspace_intent_id: UUID


class WorkspaceBindingView(WorkspaceSchema):
    id: UUID
    kind: WorkspaceKind
    display_name: str = Field(min_length=1, max_length=255)
    display_path: str = Field(pattern=r"^…/[^/\\]+$")
    status: WorkspaceBindingStatus
    binding_version: int = Field(gt=0)
    sync_policy_version: int = Field(gt=0)
    last_validated_at: datetime | None


class WorkspaceView(WorkspaceSchema):
    is_listed: bool = True
    id: UUID
    system_key: str | None = Field(default=None, max_length=100)
    name: str = Field(min_length=1, max_length=120)
    kind: WorkspaceKind
    status: WorkspaceStatus
    sort_order: int = Field(ge=0)
    primary_workspace: WorkspaceBindingView
    created_at: datetime | None = None
    updated_at: datetime | None = None


class WorkspaceDisplayView(WorkspaceSchema):
    workspace_id: UUID
    workspace_binding_version: int = Field(gt=0)
    display_path: str = Field(min_length=1, max_length=32767)


class RuntimeBindingView(WorkspaceSchema):
    workspace_id: UUID
    workspace_binding_version: int = Field(gt=0)
    workspace_status: Literal[WorkspaceStatus.ACTIVE]
    binding_availability: Literal["available"]
    sync_policy_version: int = Field(gt=0)


class WorkspaceFolderIntentSummary(WorkspaceSchema):
    id: UUID
    display_name: str = Field(min_length=1, max_length=255)
    display_path: str = Field(pattern=r"^…/[^/\\]+$")
    expires_at: datetime
