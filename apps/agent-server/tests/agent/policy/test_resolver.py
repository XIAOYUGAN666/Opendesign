from app.agent.policy.resolver import load_builtin_harness_policy, resolve_policy


def test_resolve_status_query_policy_routes_to_provider_status() -> None:
    policies = load_builtin_harness_policy()
    policy = resolve_policy("status_query", policies)

    assert policy.routePolicy.route == "deterministic"
    assert policy.routePolicy.workflow == "provider_status"
    assert policy.toolBudget.maxToolCalls == 0


def test_software_write_policy_allows_read_back_with_mvp_budget() -> None:
    policies = load_builtin_harness_policy()
    policy = resolve_policy("software_write", policies)

    assert "read" in policy.allowedActions
    assert {"create", "update"}.issubset(set(policy.allowedActions))
    assert policy.toolBudget.maxToolCalls >= 3
    assert policy.approvalPolicy.requiresApproval is True
