from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.agent.permission_profile.types import PermissionProfile


class RunPermissionSnapshot(BaseModel):
    """Permission authority frozen for a logical run, including its resume attempts."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    schema_version: Literal[1] = Field(default=1, alias="schemaVersion")
    thread_id: UUID = Field(alias="threadId")
    logical_run_id: UUID = Field(alias="logicalRunId")
    workspace_id: UUID = Field(alias="workspaceId")
    workspace_binding_version: int = Field(alias="workspaceBindingVersion", gt=0, strict=True)
    permission_profile: PermissionProfile = Field(alias="permissionProfile")
    permission_profile_revision: int = Field(alias="permissionProfileRevision", ge=0, strict=True)
    rules_revision: int = Field(alias="rulesRevision", ge=0, strict=True)

    @property
    def reviewer_route(self) -> Literal["human", "automatic", "none"]:
        return reviewer_route_for_profile(self.permission_profile)


class EffectiveRunContext(BaseModel):
    """Frozen, server-only authority for one Workspace execution attempt."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    schema_version: Literal[3] = Field(default=3, alias="schemaVersion")
    web_access_enabled: bool = Field(alias="webAccessEnabled", strict=True)
    thread_id: UUID = Field(alias="threadId")
    logical_run_id: UUID = Field(alias="logicalRunId")
    workspace_id: UUID = Field(alias="workspaceId")
    workspace_binding_version: int = Field(
        alias="workspaceBindingVersion", gt=0, strict=True
    )
    workspace_task_id: UUID | None = Field(default=None, alias="workspaceTaskId")
    workspace_overlay_version: int | None = Field(
        default=None, alias="workspaceOverlayVersion", ge=0, strict=True
    )
    workspace_snapshot_id: UUID | None = Field(
        default=None, alias="workspaceSnapshotId"
    )
    workspace_run_lease_id: UUID | None = Field(
        default=None, alias="workspaceRunLeaseId"
    )
    sandbox_generation: int | None = Field(
        default=None, alias="sandboxGeneration", gt=0, strict=True
    )
    sandbox_network_mode: Literal["offline", "online"] = Field(
        default="offline", alias="sandboxNetworkMode"
    )
    permission_profile: PermissionProfile = Field(alias="permissionProfile")
    permission_profile_revision: int = Field(
        alias="permissionProfileRevision", gt=0, strict=True
    )
    reviewer_route: Literal["human", "automatic", "none"] = Field(alias="reviewerRoute")
    plugin_scope_ref: str | None = Field(default=None, alias="pluginScopeRef", pattern=r"^ps_[0-9a-f]{32}$")

    def storage_value(self) -> dict[str, object]:
        """Safe persistence view: no sandbox id, host path or credential."""

        value = {
            "schemaVersion": self.schema_version,
            "webAccessEnabled": self.web_access_enabled,
            "threadId": str(self.thread_id),
            "logicalRunId": str(self.logical_run_id),
            "workspaceId": str(self.workspace_id),
            "workspaceBindingVersion": self.workspace_binding_version,
            "workspaceTaskId": (
                None if self.workspace_task_id is None else str(self.workspace_task_id)
            ),
            "workspaceOverlayVersion": self.workspace_overlay_version,
            "workspaceSnapshotId": (
                None
                if self.workspace_snapshot_id is None
                else str(self.workspace_snapshot_id)
            ),
            "workspaceRunLeaseId": (
                None
                if self.workspace_run_lease_id is None
                else str(self.workspace_run_lease_id)
            ),
            "sandboxGeneration": self.sandbox_generation,
            "sandboxNetworkMode": self.sandbox_network_mode,
            "permissionProfile": self.permission_profile,
            "permissionProfileRevision": self.permission_profile_revision,
            "reviewerRoute": self.reviewer_route,
        }
        if self.plugin_scope_ref is not None:
            value["pluginScopeRef"] = self.plugin_scope_ref
        return value


def reviewer_route_for_profile(
    profile: PermissionProfile,
) -> Literal["human", "automatic", "none"]:
    if profile == "ask_user":
        return "human"
    if profile == "auto_review":
        return "automatic"
    return "none"
