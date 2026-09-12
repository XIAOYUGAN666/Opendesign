from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.agent.params.middleware.approval.grants import (
    ExactActionGrantDescriptor,
    issue_exact_action_grant,
    matches_thread_grant,
)
from app.agent.params.middleware.approval.normalizer import ActionNormalizer
from app.agent.run_context import EffectiveRunContext


def context(**updates: object) -> EffectiveRunContext:
    values: dict[str, object] = {
        "thread_id": uuid4(),
        "logical_run_id": uuid4(),
        "project_id": uuid4(),
        "workspace_binding_version": 2,
        "workspace_snapshot_id": uuid4(),
        "workspace_run_lease_id": uuid4(),
        "sandbox_generation": 3,
        "permission_profile": "ask_user",
        "permission_profile_revision": 4,
        "reviewer_route": "human",
    }
    values.update(updates)
    return EffectiveRunContext(**values)


def action():
    return ActionNormalizer().normalize(
        {"id": "call", "name": "execute", "args": {"command": "echo work"}}
    )


def test_exact_server_issued_grant_matches_only_every_bound_dimension() -> None:
    effective = context()
    grant = issue_exact_action_grant(
        source_interrupt_id="interrupt-1",
        action=action(),
        effective=effective,
        descriptor=ExactActionGrantDescriptor(normalized_action_hash=action().normalized_action_hash),
    )

    assert matches_thread_grant(grant=grant, action=action(), effective=effective)
    for field, value in {
        "thread_id": uuid4(),
        "project_id": uuid4(),
        "workspace_binding_version": 9,
        "sandbox_generation": 9,
        "permission_profile_revision": 9,
    }.items():
        assert not matches_thread_grant(
            grant=grant, action=action(), effective=effective.model_copy(update={field: value})
        )
    changed = ActionNormalizer().normalize(
        {"id": "call", "name": "execute", "args": {"command": "echo changed"}}
    )
    assert not matches_thread_grant(grant=grant, action=changed, effective=effective)
    assert not matches_thread_grant(
        grant=replace(grant, revoked=True),
        action=action(),
        effective=effective,
    )
    assert not matches_thread_grant(
        grant=replace(grant, policy_schema_version=2), action=action(), effective=effective,
    )


def test_descriptor_is_strict_and_never_accepts_client_hash_fields() -> None:
    with pytest.raises(ValidationError):
        ExactActionGrantDescriptor(normalized_action_hash="a" * 64, extra="client")
    with pytest.raises(ValidationError):
        ExactActionGrantDescriptor(normalized_action_hash="not-a-hash")
