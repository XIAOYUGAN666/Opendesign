from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ToolRisk = Literal["read_only", "write", "destructive", "unknown"]
ActionKind = Literal["internal", "file_read", "file_write", "execute", "permissions", "mcp", "web_read"]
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
    workspace_id: str
    workspace_binding_version: int | None
    permission_profile_revision: int
    normalized_action_hash: str
    schema_version: Literal[2] = 2

    def storage_value(self) -> dict[str, object]:
        if self.workspace_binding_version is None:
            raise ValueError("schema-v2 action identity requires a workspace binding")
        return {
            "schemaVersion": 2,
            "logicalRunId": self.logical_run_id,
            "threadId": self.thread_id,
            "toolCallId": self.tool_call_id,
            "workspaceId": self.workspace_id,
            "workspaceBindingVersion": self.workspace_binding_version,
            "permissionProfileRevision": self.permission_profile_revision,
            "normalizedActionHash": self.normalized_action_hash,
        }

    @classmethod
    def from_storage(cls, value: object) -> "ActionIdentity":
        if not isinstance(value, dict):
            raise ValueError("invalid action identity")
        expected_keys = {
            "schemaVersion",
            "logicalRunId",
            "threadId",
            "toolCallId",
            "workspaceId",
            "workspaceBindingVersion",
            "permissionProfileRevision",
            "normalizedActionHash",
        }
        if (
            set(value) != expected_keys
            or type(value["schemaVersion"]) is not int
            or value["schemaVersion"] != 2
        ):
            raise ValueError("invalid action identity")
        strings = {
            key: value[key]
            for key in (
                "logicalRunId",
                "threadId",
                "toolCallId",
                "workspaceId",
                "normalizedActionHash",
            )
        }
        if not all(isinstance(item, str) and item for item in strings.values()):
            raise ValueError("invalid action identity")
        action_hash = strings["normalizedActionHash"]
        if len(action_hash) != 64 or any(
            character not in "0123456789abcdef" for character in action_hash
        ):
            raise ValueError("invalid action identity")
        revision = value["permissionProfileRevision"]
        if not isinstance(revision, int) or isinstance(revision, bool) or revision < 1:
            raise ValueError("invalid action identity")
        binding_version = value["workspaceBindingVersion"]
        if (
            not isinstance(binding_version, int)
            or isinstance(binding_version, bool)
            or binding_version < 1
        ):
            raise ValueError("invalid action identity")
        return cls(
            logical_run_id=strings["logicalRunId"],
            thread_id=strings["threadId"],
            tool_call_id=strings["toolCallId"],
            workspace_id=strings["workspaceId"],
            workspace_binding_version=binding_version,
            permission_profile_revision=revision,
            normalized_action_hash=action_hash,
        )


class ActionNormalizationError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category
