from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from deepagents import create_deep_agent
from deepagents.graph import DeepAgentState

from app.agent.governance.capability_detection import RequiredCapability
from app.agent.middleware.dynamic_prompt import DynamicPromptMiddleware
from app.agent.middleware.policy_tool_selection import PolicyToolSelectionMiddleware
from app.agent.middleware.tool_budget import ToolBudgetMiddleware
from app.agent.middleware.tool_error_policy import ToolErrorPolicyMiddleware
from app.agent.policy.models import HarnessPolicy


class GovernedDeepAgentState(DeepAgentState, total=False):
    policy: HarnessPolicy
    visibleToolNames: list[str]
    workflowProfile: str | None
    requiredCapabilities: list[RequiredCapability]
    toolCallCounts: dict[str, int]
    runtimeContext: object


@dataclass(frozen=True)
class DeepAgentRunContract:
    model: Any
    visible_tools: list[Any]
    all_tools: list[Any]
    system_prompt: str
    policy: HarnessPolicy
    workflow_profile: str | None
    backend: Any
    skills: list[str]
    context_schema: Any
    router: Any
    observability: Any
    final_interrupt: Any | None = None
    dynamic_capability_tools: Any | None = None
    state_schema: Any | None = None


def create_governed_deep_agent(contract: DeepAgentRunContract) -> Any:
    fallback_visible_names = {
        str(getattr(tool, "name", "")) for tool in contract.visible_tools
    }

    def visible_names(state: dict) -> set[str]:
        names = state.get("visibleToolNames")
        if names is None:
            return fallback_visible_names
        return {str(name) for name in names}

    middleware = [
        contract.router,
    ]
    if contract.dynamic_capability_tools is not None:
        middleware.append(contract.dynamic_capability_tools)
    middleware.extend([
        PolicyToolSelectionMiddleware(visible_names),
        DynamicPromptMiddleware(contract.system_prompt),
        ToolErrorPolicyMiddleware(contract.policy.failurePolicy),
        ToolBudgetMiddleware(contract.policy.toolBudget),
    ])
    if contract.final_interrupt is not None:
        middleware.append(contract.final_interrupt)
    middleware.append(contract.observability)

    return create_deep_agent(
        model=contract.model,
        tools=contract.visible_tools,
        system_prompt=contract.system_prompt,
        middleware=middleware,
        backend=contract.backend,
        skills=contract.skills,
        context_schema=contract.context_schema,
        state_schema=contract.state_schema or GovernedDeepAgentState,
    )
