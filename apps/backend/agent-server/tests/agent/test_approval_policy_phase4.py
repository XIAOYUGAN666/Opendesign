from __future__ import annotations

from uuid import uuid4

import pytest

from app.agent.params.middleware.approval.normalizer import ActionNormalizer
from app.agent.params.middleware.approval.policy import PermissionPolicy
from app.agent.run_context import EffectiveRunContext, reviewer_route_for_profile


def effective(profile: str, network_mode: str | None = None) -> EffectiveRunContext:
    return EffectiveRunContext(
        thread_id=uuid4(),
        logical_run_id=uuid4(),
        project_id=uuid4(),
        workspace_binding_version=1,
        workspace_snapshot_id=uuid4(),
        workspace_run_lease_id=uuid4(),
        sandbox_generation=1,
        sandbox_network_mode=(
            network_mode
            if network_mode is not None
            else ("online" if profile == "full_access" else "offline")
        ),
        permission_profile=profile,
        permission_profile_revision=1,
        reviewer_route=reviewer_route_for_profile(profile),
    )


@pytest.mark.parametrize(
    ("profile", "name", "args", "route"),
    [
        ("ask_user", "write_file", {"file_path": "/workspace/a", "content": "x"}, "allow"),
        ("auto_review", "write_file", {"file_path": "/workspace/a", "content": "x"}, "allow"),
        ("full_access", "write_file", {"file_path": "/workspace/a", "content": "x"}, "allow"),
        ("ask_user", "execute", {"command": "pwd"}, "allow"),
        ("auto_review", "execute", {"command": "pwd"}, "allow"),
        ("full_access", "execute", {"command": "pwd"}, "allow"),
        ("ask_user", "execute", {"command": "echo x"}, "human"),
        ("auto_review", "execute", {"command": "echo x"}, "review"),
        ("full_access", "execute", {"command": "echo x"}, "allow"),
    ],
)
def test_profile_matrix(profile: str, name: str, args: dict[str, object], route: str) -> None:
    mode = "online" if profile == "full_access" else "offline"
    action = ActionNormalizer().normalize(
        {"id": "call", "name": name, "args": args}, network_mode=mode
    )
    assert PermissionPolicy().evaluate(
        profile=profile, action=action, effective=effective(profile), matching_grant=None
    ).route == route


def test_context_profile_mismatch_hard_denies_before_full_access_branch() -> None:
    action = ActionNormalizer().normalize(
        {"id": "call", "name": "execute", "args": {"command": "echo x"}}
    )
    result = PermissionPolicy().evaluate(
        profile="full_access", action=action, effective=effective("ask_user"), matching_grant=None
    )
    assert result.route == "deny"
    assert result.reason_code == "PROFILE_CONTEXT_MISMATCH"


@pytest.mark.parametrize(
    ("profile", "network_mode"),
    [
        ("ask_user", "online"),
        ("auto_review", "online"),
        ("full_access", "offline"),
    ],
)
def test_profile_network_mismatch_hard_denies_before_grant_or_reviewer(
    profile: str, network_mode: str
) -> None:
    action = ActionNormalizer().normalize(
        {"id": "call", "name": "execute", "args": {"command": "echo x"}},
        network_mode=network_mode,
    )
    result = PermissionPolicy().evaluate(
        profile=profile,
        action=action,
        effective=effective(profile, network_mode),
        matching_grant=None,
    )

    assert result.route == "deny"
    assert result.reason_code == "NETWORK_PROFILE_MISMATCH"
