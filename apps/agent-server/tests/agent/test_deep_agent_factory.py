from unittest.mock import MagicMock

from app.agent.deep_agent.factory import DeepAgentRunContract, create_governed_deep_agent
from app.agent.middleware.dynamic_prompt import DynamicPromptMiddleware
from app.agent.middleware.policy_tool_selection import PolicyToolSelectionMiddleware
from app.agent.middleware.tool_budget import ToolBudgetMiddleware
from app.agent.middleware.tool_error_policy import ToolErrorPolicyMiddleware
from app.agent.policy.models import (
    ApprovalPolicy,
    FailurePolicy,
    HarnessPolicy,
    RoutePolicy,
    ToolBudget,
)


def policy() -> HarnessPolicy:
    return HarnessPolicy(
        allowedDomains=["web"],
        allowedActions=["read"],
        allowedRisks=["read"],
        toolBudget=ToolBudget(maxToolCalls=1),
        failurePolicy=FailurePolicy(),
        approvalPolicy=ApprovalPolicy(requiresApproval=False),
        routePolicy=RoutePolicy(route="deep_agent"),
    )


def test_deep_agent_factory_receives_resolved_run_contract(monkeypatch) -> None:
    create_deep_agent = MagicMock(return_value="agent")
    monkeypatch.setattr(
        "app.agent.deep_agent.factory.create_deep_agent",
        create_deep_agent,
    )
    visible_tool = MagicMock(name="visible_tool")
    visible_tool.name = "web_search"
    hidden_tool = MagicMock(name="hidden_tool")
    hidden_tool.name = "blocked_tool"
    router = object()
    observability = object()
    final_interrupt = object()
    dynamic_capability_tools = object()
    contract = DeepAgentRunContract(
        model=object(),
        visible_tools=[visible_tool],
        all_tools=[visible_tool, hidden_tool],
        system_prompt="base prompt",
        policy=policy(),
        workflow_profile=None,
        backend=object(),
        skills=["/skills"],
        context_schema=object,
        router=router,
        observability=observability,
        final_interrupt=final_interrupt,
        dynamic_capability_tools=dynamic_capability_tools,
    )

    result = create_governed_deep_agent(contract)

    assert result == "agent"
    kwargs = create_deep_agent.call_args.kwargs
    assert kwargs["tools"] == [visible_tool]
    middleware = kwargs["middleware"]
    assert any(item is router for item in middleware)
    assert middleware.index(dynamic_capability_tools) < next(
        index
        for index, item in enumerate(middleware)
        if isinstance(item, PolicyToolSelectionMiddleware)
    )
    assert any(isinstance(item, PolicyToolSelectionMiddleware) for item in middleware)
    assert any(isinstance(item, DynamicPromptMiddleware) for item in middleware)
    assert any(isinstance(item, ToolBudgetMiddleware) for item in middleware)
    assert any(isinstance(item, ToolErrorPolicyMiddleware) for item in middleware)
    assert any(item is final_interrupt for item in middleware)
    assert any(item is observability for item in middleware)
    assert kwargs["state_schema"].__name__ == "GovernedDeepAgentState"
    assert "interrupt_on" not in kwargs
