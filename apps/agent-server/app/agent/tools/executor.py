from __future__ import annotations

import inspect
from collections.abc import Callable, Mapping
from typing import Any

from app.agent.capabilities.models import CapabilityRegistry
from app.agent.policy.models import HarnessPolicy
from app.agent.tools.inventory import ToolInventory, ToolInventoryItem
from app.agent.tools.runtime_state import ToolRuntime, ToolRuntimeState


class ToolExecutionRejected(RuntimeError):
    def __init__(self, error_class: str, message: str) -> None:
        self.error_class = error_class
        super().__init__(message)


class GovernedToolExecutor:
    def __init__(
        self,
        *,
        inventory: ToolInventory,
        read_capabilities: Callable[[], CapabilityRegistry],
        read_runtime: Callable[[], ToolRuntimeState],
        policy: HarnessPolicy,
        tool_call_counts: Mapping[str, int] | None = None,
    ) -> None:
        self._inventory = inventory
        self._read_capabilities = read_capabilities
        self._read_runtime = read_runtime
        self._policy = policy
        self._tool_call_counts = dict(tool_call_counts or {})

    async def execute(self, tool_name: str, arguments: dict[str, object]) -> Any:
        item = self._inventory.by_name(tool_name)
        capabilities = self._read_capabilities()
        runtime = self._read_runtime()
        runtime_tool = _runtime_tool(runtime, item)
        self._guard_runtime(item, runtime, runtime_tool)
        self._guard_policy(item, capabilities)
        self._guard_budget(item)
        result = _invoke_handler(item, arguments)
        if inspect.isawaitable(result):
            result = await result
        self._tool_call_counts[item.name] = self._tool_call_counts.get(item.name, 0) + 1
        return result

    def _guard_runtime(
        self,
        item: ToolInventoryItem,
        runtime: ToolRuntimeState,
        runtime_tool: ToolRuntime,
    ) -> None:
        if item.providerId not in runtime.running_provider_ids():
            raise ToolExecutionRejected(
                "provider_stopped",
                f"Provider is not running: {item.providerId}",
            )
        if not runtime_tool.enabled:
            raise ToolExecutionRejected(
                "tool_disabled",
                f"Runtime tool is disabled: {item.name}",
            )

    def _guard_policy(
        self,
        item: ToolInventoryItem,
        capabilities: CapabilityRegistry,
    ) -> None:
        capability = capabilities.by_id(item.capabilityId)
        if capability.domain not in self._policy.allowedDomains:
            raise ToolExecutionRejected(
                "policy_blocked",
                f"Capability domain is not allowed: {capability.domain}",
            )
        if item.action not in self._policy.allowedActions:
            raise ToolExecutionRejected(
                "policy_blocked",
                f"Tool action is not allowed: {item.action}",
            )
        if not set(item.risks).issubset(set(self._policy.allowedRisks)):
            raise ToolExecutionRejected(
                "policy_blocked",
                f"Tool risks are not allowed: {', '.join(item.risks)}",
            )

    def _guard_budget(self, item: ToolInventoryItem) -> None:
        total_calls = sum(self._tool_call_counts.values())
        if total_calls >= self._policy.toolBudget.maxToolCalls:
            raise ToolExecutionRejected(
                "budget_exhausted",
                "Tool call budget is exhausted.",
            )
        per_tool_limit = self._policy.toolBudget.maxCallsPerTool.get(item.name)
        if per_tool_limit is not None and self._tool_call_counts.get(item.name, 0) >= per_tool_limit:
            raise ToolExecutionRejected(
                "budget_exhausted",
                f"Tool call budget is exhausted for {item.name}.",
            )


def _runtime_tool(runtime: ToolRuntimeState, item: ToolInventoryItem) -> ToolRuntime:
    for tool in runtime.tools:
        if (
            tool.toolName == item.name
            and tool.providerId == item.providerId
            and tool.capabilityId == item.capabilityId
        ):
            return tool
    raise ToolExecutionRejected("tool_unavailable", f"Runtime tool is missing: {item.name}")


def _invoke_handler(item: ToolInventoryItem, arguments: dict[str, object]) -> Any:
    handler = item.handler
    if handler is None:
        raise ToolExecutionRejected("missing_handler", f"Tool handler is missing: {item.name}")
    if hasattr(handler, "invoke"):
        return handler.invoke(arguments)
    if callable(handler):
        return handler(arguments)
    raise ToolExecutionRejected("missing_handler", f"Tool handler is not callable: {item.name}")
