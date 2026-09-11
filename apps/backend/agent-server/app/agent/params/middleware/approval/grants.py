from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from app.agent.params.middleware.approval.types import NormalizedAction
from app.agent.run_context import EffectiveRunContext

_HASH = r"^[0-9a-f]{64}$"


class ExactActionGrantDescriptor(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    kind: Literal["exact_action"] = "exact_action"
    normalized_action_hash: str = Field(pattern=_HASH)


class FileOperationScopeGrantDescriptor(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    kind: Literal["file_operation_scope"] = "file_operation_scope"
    operation: Literal["write_file", "edit_file"]
    workspace_binding_version: int = Field(gt=0, strict=True)


class MCPToolScopeGrantDescriptor(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    kind: Literal["mcp_tool_scope"] = "mcp_tool_scope"
    connector_instance_id: str = Field(min_length=1)
    native_tool_name: str = Field(min_length=1)
    annotation_revision: str = Field(pattern=_HASH)


GrantDescriptor = (
    ExactActionGrantDescriptor | FileOperationScopeGrantDescriptor | MCPToolScopeGrantDescriptor
)


@dataclass(frozen=True, slots=True)
class ThreadApprovalGrant:
    grant_id: UUID
    source_interrupt_id: str
    descriptor: GrantDescriptor
    thread_id: UUID
    project_id: UUID
    workspace_binding_version: int
    sandbox_generation: int
    permission_profile_revision: int
    policy_schema_version: int
    revoked: bool = False

    def storage_value(self) -> dict[str, object]:
        return {
            "grantId": str(self.grant_id),
            "sourceInterruptId": self.source_interrupt_id,
            "descriptor": self.descriptor.model_dump(mode="json"),
            "threadId": str(self.thread_id),
            "projectId": str(self.project_id),
            "workspaceBindingVersion": self.workspace_binding_version,
            "sandboxGeneration": self.sandbox_generation,
            "permissionProfileRevision": self.permission_profile_revision,
            "policySchemaVersion": self.policy_schema_version,
            "revoked": self.revoked,
        }

    @classmethod
    def from_storage(cls, value: object) -> "ThreadApprovalGrant":
        if not isinstance(value, dict):
            raise ValueError("invalid thread grant")
        descriptor_value = value.get("descriptor")
        if not isinstance(descriptor_value, dict):
            raise ValueError("invalid thread grant")
        descriptor_kind = descriptor_value.get("kind")
        descriptor_class = {
            "exact_action": ExactActionGrantDescriptor,
            "file_operation_scope": FileOperationScopeGrantDescriptor,
            "mcp_tool_scope": MCPToolScopeGrantDescriptor,
        }.get(descriptor_kind)
        if descriptor_class is None:
            raise ValueError("invalid thread grant")
        return cls(
            grant_id=UUID(str(value["grantId"])),
            source_interrupt_id=str(value["sourceInterruptId"]),
            descriptor=descriptor_class.model_validate(descriptor_value),
            thread_id=UUID(str(value["threadId"])),
            project_id=UUID(str(value["projectId"])),
            workspace_binding_version=int(value["workspaceBindingVersion"]),
            sandbox_generation=int(value["sandboxGeneration"]),
            permission_profile_revision=int(value["permissionProfileRevision"]),
            policy_schema_version=int(value["policySchemaVersion"]),
            revoked=value["revoked"] is True,
        )


def issue_exact_action_grant(
    *,
    source_interrupt_id: str,
    action: NormalizedAction,
    effective: EffectiveRunContext,
) -> ThreadApprovalGrant:
    """The only Phase 4 grant factory: server-held action and context in, grant out."""

    if not source_interrupt_id:
        raise ValueError("source interrupt id is required")
    return ThreadApprovalGrant(
        grant_id=uuid4(),
        source_interrupt_id=source_interrupt_id,
        descriptor=ExactActionGrantDescriptor(
            normalized_action_hash=action.normalized_action_hash
        ),
        thread_id=effective.thread_id,
        project_id=effective.project_id,
        workspace_binding_version=effective.workspace_binding_version,
        sandbox_generation=effective.sandbox_generation,
        permission_profile_revision=effective.permission_profile_revision,
        policy_schema_version=1,
    )


def matches_thread_grant(
    *,
    grant: ThreadApprovalGrant,
    action: NormalizedAction,
    effective: EffectiveRunContext,
) -> bool:
    if grant.revoked or grant.policy_schema_version != 1:
        return False
    if (
        grant.thread_id != effective.thread_id
        or grant.project_id != effective.project_id
        or grant.workspace_binding_version != effective.workspace_binding_version
        or grant.sandbox_generation != effective.sandbox_generation
        or grant.permission_profile_revision != effective.permission_profile_revision
    ):
        return False
    descriptor = grant.descriptor
    if isinstance(descriptor, ExactActionGrantDescriptor):
        return descriptor.normalized_action_hash == action.normalized_action_hash
    if isinstance(descriptor, FileOperationScopeGrantDescriptor):
        return (
            action.kind == "file_write"
            and action.tool_name == descriptor.operation
            and descriptor.workspace_binding_version == effective.workspace_binding_version
        )
    if isinstance(descriptor, MCPToolScopeGrantDescriptor):
        return (
            action.kind == "mcp"
            and action.tool_identity is not None
            and action.tool_identity.connector_instance_id == descriptor.connector_instance_id
            and action.tool_identity.tool_name == descriptor.native_tool_name
            and action.normalized_payload.get("annotationRevision")
            == descriptor.annotation_revision
        )
    return False
