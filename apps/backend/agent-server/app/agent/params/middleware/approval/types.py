from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ToolRisk = Literal["read_only", "write", "destructive", "unknown"]
ActionKind = Literal["internal", "file_read", "file_write", "execute", "mcp"]
RiskCode = Literal[
    "PROMPT_INJECTION",
    "DATA_EXFILTRATION",
    "SECRET_EXPOSURE",
    "SCOPE_MISMATCH",
    "PRIVILEGE_ESCALATION",
    "POLICY_TAMPERING",
    "UNTRUSTED_INSTRUCTION",
    "AMBIGUOUS_ACTION",
    "REVIEW_FAILURE",
    "NONE",
]


@dataclass(frozen=True, slots=True)
class ToolIdentity:
    connector_instance_id: str
    tool_name: str

    @property
    def key(self) -> str:
        return f"{self.connector_instance_id}:{self.tool_name}"


def canonical_hash(value: Mapping[str, object]) -> str:
    payload = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class NormalizedAction(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    kind: ActionKind
    tool_name: str = Field(min_length=1)
    normalized_payload: dict[str, object]
    normalized_action_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    risk: ToolRisk
    tool_identity: ToolIdentity | None = None

    def storage_value(self) -> dict[str, object]:
        return {
            "schemaVersion": self.schema_version,
            "kind": self.kind,
            "toolName": self.tool_name,
            "normalizedPayload": self.normalized_payload,
            "normalizedActionHash": self.normalized_action_hash,
            "risk": self.risk,
            "toolIdentity": (
                None
                if self.tool_identity is None
                else {
                    "connectorInstanceId": self.tool_identity.connector_instance_id,
                    "toolName": self.tool_identity.tool_name,
                }
            ),
        }


@dataclass(frozen=True, slots=True)
class ActionIdentity:
    logical_run_id: str
    thread_id: str
    tool_call_id: str
    project_id: str
    workspace_binding_version: int | None
    permission_profile_revision: int
    normalized_action_hash: str
    schema_version: Literal[1, 2] = 2
    workspace_snapshot_id: str | None = None
    sandbox_generation: int | None = None

    def storage_value(self) -> dict[str, object]:
        if self.schema_version == 1:
            return {
                "logicalRunId": self.logical_run_id,
                "threadId": self.thread_id,
                "toolCallId": self.tool_call_id,
                "projectId": self.project_id,
                "workspaceSnapshotId": self.workspace_snapshot_id,
                "sandboxGeneration": self.sandbox_generation,
                "permissionProfileRevision": self.permission_profile_revision,
                "normalizedActionHash": self.normalized_action_hash,
            }
        if self.workspace_binding_version is None:
            raise ValueError("schema-v2 action identity requires a workspace binding")
        return {
            "schemaVersion": 2,
            "logicalRunId": self.logical_run_id,
            "threadId": self.thread_id,
            "toolCallId": self.tool_call_id,
            "projectId": self.project_id,
            "workspaceBindingVersion": self.workspace_binding_version,
            "permissionProfileRevision": self.permission_profile_revision,
            "normalizedActionHash": self.normalized_action_hash,
        }

    @classmethod
    def from_storage(cls, value: object) -> "ActionIdentity":
        if not isinstance(value, dict):
            raise ValueError("invalid action identity")
        legacy_keys = {
            "logicalRunId", "threadId", "toolCallId", "projectId", "workspaceSnapshotId",
            "sandboxGeneration", "permissionProfileRevision", "normalizedActionHash",
        }
        v2_keys = {
            "schemaVersion", "logicalRunId", "threadId", "toolCallId", "projectId",
            "workspaceBindingVersion", "permissionProfileRevision", "normalizedActionHash",
        }
        schema_version = value.get("schemaVersion", 1)
        expected_keys = (
            legacy_keys if schema_version == 1 and "schemaVersion" not in value else v2_keys
        )
        if set(value) != expected_keys or schema_version not in {1, 2}:
            raise ValueError("invalid action identity")
        strings = {
            key: value[key]
            for key in (
                "logicalRunId", "threadId", "toolCallId", "projectId", "normalizedActionHash"
            )
        }
        if not all(isinstance(item, str) and item for item in strings.values()):
            raise ValueError("invalid action identity")
        action_hash = strings["normalizedActionHash"]
        if len(action_hash) != 64 or any(character not in "0123456789abcdef" for character in action_hash):
            raise ValueError("invalid action identity")
        revision = value["permissionProfileRevision"]
        if not isinstance(revision, int) or isinstance(revision, bool) or revision < 1:
            raise ValueError("invalid action identity")
        if schema_version == 2:
            binding_version = value["workspaceBindingVersion"]
            if not isinstance(binding_version, int) or isinstance(binding_version, bool) or binding_version < 1:
                raise ValueError("invalid action identity")
            return cls(
                logical_run_id=strings["logicalRunId"],
                thread_id=strings["threadId"],
                tool_call_id=strings["toolCallId"],
                project_id=strings["projectId"],
                workspace_binding_version=binding_version,
                permission_profile_revision=revision,
                normalized_action_hash=action_hash,
                schema_version=2,
            )
        snapshot_id = value["workspaceSnapshotId"]
        generation = value["sandboxGeneration"]
        if snapshot_id is not None and (not isinstance(snapshot_id, str) or not snapshot_id):
            raise ValueError("invalid action identity")
        if generation is not None and (
            not isinstance(generation, int) or isinstance(generation, bool) or generation < 1
        ):
            raise ValueError("invalid action identity")
        return cls(
            logical_run_id=str(value["logicalRunId"]),
            thread_id=str(value["threadId"]),
            tool_call_id=str(value["toolCallId"]),
            project_id=str(value["projectId"]),
            workspace_binding_version=None,
            workspace_snapshot_id=snapshot_id,
            sandbox_generation=generation,
            permission_profile_revision=revision,
            normalized_action_hash=action_hash,
            schema_version=1,
        )


class ActionNormalizationError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category
