from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain.agents.middleware.types import ToolCallRequest
from langchain_core.messages import ToolMessage

from app.agent.policy.models import ToolBudget


class ToolBudgetMiddleware(AgentMiddleware):
    tools = ()

    def __init__(
        self,
        budget: ToolBudget | int | Callable[[dict], ToolBudget | int | None] | None = None,
    ) -> None:
        self.budget = budget

    def guard(self, request: ToolCallRequest) -> ToolMessage | None:
        budget = self._budget(request.state)
        counts = request.state.get("toolCallCounts", {})
        total = sum(int(value) for value in counts.values())
        name = request.tool_call["name"]
        per_tool_limit = budget.maxCallsPerTool.get(name)
        if total < budget.maxToolCalls and (
            per_tool_limit is None or int(counts.get(name, 0)) < per_tool_limit
        ):
            return None
        return ToolMessage(
            content=f"Tool budget exhausted before calling {name}.",
            tool_call_id=request.tool_call["id"],
            name=name,
            status="error",
        )

    def wrap_tool_call(self, request: ToolCallRequest, handler: Any) -> Any:
        rejected = self.guard(request)
        if rejected is not None:
            return rejected
        result = handler(request)
        self._record_call(request)
        return result

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Any) -> Any:
        rejected = self.guard(request)
        if rejected is not None:
            return rejected
        result = await handler(request)
        self._record_call(request)
        return result

    def _record_call(self, request: ToolCallRequest) -> None:
        counts = request.state.setdefault("toolCallCounts", {})
        name = request.tool_call["name"]
        counts[name] = int(counts.get(name, 0)) + 1

    def _budget(self, state: dict) -> ToolBudget:
        policy = state.get("policy")
        if policy is not None and getattr(policy, "toolBudget", None) is not None:
            return policy.toolBudget
        configured = self.budget(state) if callable(self.budget) else self.budget
        if isinstance(configured, ToolBudget):
            return configured
        if isinstance(configured, int):
            return ToolBudget(maxToolCalls=configured)
        return ToolBudget(maxToolCalls=0)
