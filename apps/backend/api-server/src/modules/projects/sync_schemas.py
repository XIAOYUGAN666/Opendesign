from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from src.modules.projects.enums import (
    WorkspaceChangeKind,
    WorkspaceChangeSetState,
    WorkspaceRunLeaseState,
    WorkspaceSnapshotState,
)
from src.modules.projects.schemas import ProjectSchema

Sha256Hex = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
RelativePath = Annotated[str, Field(min_length=1, max_length=1024)]


class WorkspaceRunLeaseAcquire(ProjectSchema):
    thread_id: UUID
    run_id: UUID
    workspace_binding_version: int = Field(gt=0)


class WorkspaceRunLeaseHeartbeat(ProjectSchema):
    state: WorkspaceRunLeaseState
    sandbox_generation: int | None = Field(default=None, gt=0)


class WorkspaceRunLeaseView(ProjectSchema):
    schema_version: Literal[1] = 1
    lease_id: UUID
    project_id: UUID
    thread_id: UUID
    run_id: UUID
    workspace_binding_version: int = Field(gt=0)
    workspace_revision: int = Field(gt=0)
    sync_policy_version: int = Field(gt=0)
    state: WorkspaceRunLeaseState
    heartbeat_deadline: datetime | None


class WorkspaceSnapshotView(ProjectSchema):
    schema_version: Literal[1] = 1
    snapshot_id: UUID
    project_id: UUID
    workspace_binding_version: int = Field(gt=0)
    workspace_revision: int = Field(gt=0)
    sync_policy_version: int = Field(gt=0)
    state: WorkspaceSnapshotState
    manifest_digest: Sha256Hex


class WorkspaceSnapshotEntryView(ProjectSchema):
    entry_id: UUID
    relative_path: RelativePath
    size_bytes: int = Field(ge=0)
    sha256: Sha256Hex


class WorkspaceSnapshotEntryCollection(ProjectSchema):
    schema_version: Literal[1] = 1
    snapshot_id: UUID
    manifest_digest: Sha256Hex
    items: list[WorkspaceSnapshotEntryView]
    next_cursor: int | None = Field(default=None, ge=0)


class WorkspaceUnresolvedLeaseView(ProjectSchema):
    schema_version: Literal[1] = 1
    lease_id: UUID
    project_id: UUID
    thread_id: UUID
    workspace_binding_version: int = Field(gt=0)
    state: WorkspaceRunLeaseState
    heartbeat_deadline: datetime | None
    snapshot_id: UUID | None
    sandbox_generation: int | None = Field(default=None, gt=0)
    change_set_id: UUID | None = None
    change_set_state: WorkspaceChangeSetState | None = None


class WorkspaceSnapshotCreate(ProjectSchema):
    lease_id: UUID
    workspace_binding_version: int = Field(gt=0)
    workspace_revision: int = Field(gt=0)
    sync_policy_version: int = Field(gt=0)


class WorkspaceChangeOperationBase(ProjectSchema):
    client_operation_id: UUID
    relative_path: RelativePath


class WorkspaceChangeAdd(WorkspaceChangeOperationBase):
    kind: Literal[WorkspaceChangeKind.ADD]
    result_sha256: Sha256Hex
    size_bytes: int = Field(ge=0)


class WorkspaceChangeModify(WorkspaceChangeOperationBase):
    kind: Literal[WorkspaceChangeKind.MODIFY]
    baseline_sha256: Sha256Hex
    result_sha256: Sha256Hex
    size_bytes: int = Field(ge=0)


class WorkspaceChangeDelete(WorkspaceChangeOperationBase):
    kind: Literal[WorkspaceChangeKind.DELETE]
    baseline_sha256: Sha256Hex


WorkspaceChangeOperation = Annotated[
    WorkspaceChangeAdd | WorkspaceChangeModify | WorkspaceChangeDelete,
    Field(discriminator="kind"),
]


class WorkspaceChangeSetCreate(ProjectSchema):
    snapshot_id: UUID
    sandbox_generation: int = Field(gt=0)
    operations: list[WorkspaceChangeOperation]

    @model_validator(mode="after")
    def validate_ordered_unique_operations(self) -> WorkspaceChangeSetCreate:
        client_operation_ids = [operation.client_operation_id for operation in self.operations]
        relative_paths = [operation.relative_path for operation in self.operations]
        casefolded_path_keys = [operation.relative_path.casefold() for operation in self.operations]
        if len(client_operation_ids) != len(set(client_operation_ids)):
            raise ValueError("changeset operation ids must be unique")
        if len(relative_paths) != len(set(relative_paths)):
            raise ValueError("changeset paths must be unique")
        if len(casefolded_path_keys) != len(set(casefolded_path_keys)):
            raise ValueError("changeset casefolded paths must be unique")
        return self


class WorkspaceChangeSetOperationView(ProjectSchema):
    client_operation_id: UUID
    operation_id: UUID
    content_required: bool


class WorkspaceChangeSetView(ProjectSchema):
    schema_version: Literal[1] = 1
    changeset_id: UUID
    lease_id: UUID
    snapshot_id: UUID
    sandbox_generation: int = Field(gt=0)
    state: WorkspaceChangeSetState
    expires_at: datetime | None
    operations: list[WorkspaceChangeSetOperationView]
