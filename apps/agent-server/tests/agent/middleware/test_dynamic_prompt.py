import pytest
from langchain.agents.middleware import ModelRequest

from app.agent.middleware.dynamic_prompt import DynamicPromptMiddleware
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


def test_dynamic_prompt_adds_governance_context() -> None:
    middleware = DynamicPromptMiddleware("base prompt")
    request = ModelRequest(
        model=object(),
        messages=[],
        tools=[],
        state={
            "workflowProfile": "research",
            "visibleToolNames": ["web_search"],
            "policy": policy(),
        },
    )
    captured = {}

    def handler(next_request: ModelRequest):
        captured["system_message"] = next_request.system_message
        return "ok"

    assert middleware.wrap_model_call(request, handler) == "ok"
    assert "base prompt" in captured["system_message"].content
    assert "Visible tools: web_search" in captured["system_message"].content
    assert "Allowed domains: web" in captured["system_message"].content


@pytest.mark.asyncio
async def test_dynamic_prompt_adds_governance_context_async() -> None:
    middleware = DynamicPromptMiddleware("base prompt")
    request = ModelRequest(
        model=object(),
        messages=[],
        tools=[],
        state={"visibleToolNames": []},
    )
    captured = {}

    async def handler(next_request: ModelRequest):
        captured["system_message"] = next_request.system_message
        return "ok"

    assert await middleware.awrap_model_call(request, handler) == "ok"
    assert "Visible tools: none" in captured["system_message"].content
