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
    workspace_snapshot_id: str
    sandbox_generation: int
    permission_profile_revision: int
    normalized_action_hash: str

    def storage_value(self) -> dict[str, object]:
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

    @classmethod
    def from_storage(cls, value: object) -> "ActionIdentity":
        if not isinstance(value, dict):
            raise ValueError("invalid action identity")
        required = {
            "logicalRunId", "threadId", "toolCallId", "projectId", "workspaceSnapshotId",
            "sandboxGeneration", "permissionProfileRevision", "normalizedActionHash",
        }
        if set(value) != required:
            raise ValueError("invalid action identity")
        strings = {key: value[key] for key in required if key not in {"sandboxGeneration", "permissionProfileRevision"}}
        if not all(isinstance(item, str) and item for item in strings.values()):
            raise ValueError("invalid action identity")
        generation, revision = value["sandboxGeneration"], value["permissionProfileRevision"]
        if (
            not isinstance(generation, int) or isinstance(generation, bool) or generation < 1
            or not isinstance(revision, int) or isinstance(revision, bool) or revision < 1
        ):
            raise ValueError("invalid action identity")
        return cls(
            logical_run_id=str(value["logicalRunId"]),
            thread_id=str(value["threadId"]),
            tool_call_id=str(value["toolCallId"]),
            project_id=str(value["projectId"]),
            workspace_snapshot_id=str(value["workspaceSnapshotId"]),
            sandbox_generation=generation,
            permission_profile_revision=revision,
            normalized_action_hash=str(value["normalizedActionHash"]),
        )


class ActionNormalizationError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category
