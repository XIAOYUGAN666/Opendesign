from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.agent.params.middleware.approval.state import ApprovalMiddlewareState
from app.agent.params.middleware.approval.types import (
    ActionIdentity,
    NormalizedAction,
    ToolIdentity,
    canonical_hash,
)


def test_tool_identity_and_canonical_hash_are_stable_and_unambiguous() -> None:
    identity = ToolIdentity("ci_0123456789abcdef0123456789abcdef", "native")
    assert identity.key == "ci_0123456789abcdef0123456789abcdef:native"
    assert canonical_hash({"b": 1, "a": "中"}) == canonical_hash({"a": "中", "b": 1})


def test_action_identity_v2_round_trips_without_sandbox_generation_or_snapshot() -> None:
    value = ActionIdentity(
        logical_run_id=str(uuid4()),
        thread_id=str(uuid4()),
        tool_call_id="call",
        project_id=str(uuid4()),
        workspace_binding_version=3,
        permission_profile_revision=2,
        normalized_action_hash="a" * 64,
    )
    stored = value.storage_value()
    assert stored["schemaVersion"] == 2
    assert "sandboxGeneration" not in stored
    assert "workspaceSnapshotId" not in stored
    assert ActionIdentity.from_storage(stored) == value
    with pytest.raises(ValueError):
        ActionIdentity.from_storage({**stored, "credential": "forged"})


def test_action_identity_v1_is_readable_but_remains_generation_bound() -> None:
    legacy = {
        "logicalRunId": str(uuid4()),
        "threadId": str(uuid4()),
        "toolCallId": "call",
        "projectId": str(uuid4()),
        "workspaceSnapshotId": str(uuid4()),
        "sandboxGeneration": 1,
        "permissionProfileRevision": 2,
        "normalizedActionHash": "a" * 64,
    }
    identity = ActionIdentity.from_storage(legacy)
    assert identity.schema_version == 1
    assert identity.storage_value() == legacy


def test_normalized_action_rejects_extra_fields_and_invalid_hashes() -> None:
    with pytest.raises(ValidationError):
        NormalizedAction(
            kind="execute",
            tool_name="execute",
            normalized_payload={},
            normalized_action_hash="bad",
            risk="destructive",
        )
    assert set(ApprovalMiddlewareState.__annotations__) >= {
        "effective_run_context",
        "pending_permission_actions",
        "permission_evaluations",
        "execution_permits",
        "thread_approval_grants",
        "review_attempts",
    }
