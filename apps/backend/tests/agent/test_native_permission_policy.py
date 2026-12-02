from uuid import uuid4

import pytest

from src.agent.approvals.normalizer import ActionNormalizer
from src.agent.approvals.policy import PermissionPolicy
from src.agent.execution.contracts_generated import PreparedExecution
from src.agent.runtime.run_context import EffectiveRunContext, reviewer_route_for_profile


@pytest.mark.parametrize(
    ("profile", "decision", "route"),
    [
        ("ask_user", "allow", "allow"),
        ("auto_review", "allow", "allow"),
        ("ask_user", "needsApproval", "human"),
        ("auto_review", "needsApproval", "review"),
        ("full_access", "needsHumanApproval", "human"),
        ("full_access", "forbidden", "deny"),
    ],
)
def test_native_decision_controls_run_approval(profile, decision, route):
    action = ActionNormalizer().normalize(
        {"id": "a", "name": "execute", "args": {"command": "Write-Output x"}}
    )
    prepared = PreparedExecution(
        executionId="f" * 64, approvalId=uuid4(), decision=decision, scopes=[]
    )
    context = EffectiveRunContext(
        threadId=uuid4(),
        logicalRunId=uuid4(),
        workspaceId=uuid4(),
        workspaceBindingVersion=1,
        permissionProfile=profile,
        permissionProfileRevision=1,
        reviewerRoute=reviewer_route_for_profile(profile),
        webAccessEnabled=False,
    )
    result = PermissionPolicy().evaluate(
        profile=profile,
        action=action,
        effective=context,
        matching_grant=None,
        native_preparation=prepared,
    )
    assert result.route == route
    if decision == "needsHumanApproval":
        assert result.grant_descriptor is None


def effective(profile: str) -> EffectiveRunContext:
    return EffectiveRunContext(
        web_access_enabled=False,
        thread_id=uuid4(),
        logical_run_id=uuid4(),
        workspace_id=uuid4(),
        workspace_binding_version=1,
        permission_profile=profile,
        permission_profile_revision=1,
        reviewer_route=reviewer_route_for_profile(profile),
    )




@pytest.mark.parametrize("profile", ["ask_user", "auto_review", "full_access"])
def test_scoped_knowledge_subagent_task_is_internal_and_baseline_allowed(
    profile: str,
) -> None:
    action = ActionNormalizer().normalize(
        {
            "id": "call",
            "name": "task",
            "args": {
                "description": "Find documented evidence",
                "subagent_type": "knowledge-researcher",
            },
        },
    )
    decision = PermissionPolicy().evaluate(
        profile=profile,
        action=action,
        effective=effective(profile),
        matching_grant=None,
    )
    assert decision.route == "allow"
    assert decision.grant_descriptor is None


def test_context_profile_mismatch_hard_denies_before_full_access_branch() -> None:
    action = ActionNormalizer().normalize(
        {"id": "call", "name": "execute", "args": {"command": "echo x"}}
    )
    result = PermissionPolicy().evaluate(
        profile="full_access",
        action=action,
        effective=effective("ask_user"),
        matching_grant=None,
    )
    assert result.route == "deny"
    assert result.reason_code == "PROFILE_CONTEXT_MISMATCH"


def test_ask_human_action_has_a_server_held_exact_descriptor_only() -> None:
    human_action = ActionNormalizer().normalize(
        {"id": "call", "name": "execute", "args": {"command": "echo x"}}
    )
    human = PermissionPolicy().evaluate(
        profile="ask_user",
        action=human_action,
        effective=effective("ask_user"),
        matching_grant=None,
    )
    denied = PermissionPolicy().evaluate(
        profile="full_access",
        action=human_action,
        effective=effective("ask_user"),
        matching_grant=None,
    )

    assert human.route == "human"
    assert human.grant_descriptor is not None
    assert (
        human.grant_descriptor.normalized_action_hash
        == human_action.normalized_action_hash
    )
    assert denied.route == "deny"
    assert denied.grant_descriptor is None
