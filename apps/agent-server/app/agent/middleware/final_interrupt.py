from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any
from uuid import uuid4

from langchain.agents.middleware import AgentMiddleware
from langchain.agents.middleware.types import ToolCallRequest
from langchain_core.messages import ToolMessage
from langgraph.types import interrupt
from pydantic import ValidationError

from app.agent.capabilities.models import Capability, CapabilityRegistry
from app.agent.policy.interrupt import (
    FinalInterruptPolicyInput,
    ProviderInterruptConfig,
    resolve_final_interrupt_policy,
)
from app.agent.policy.models import HarnessPolicy
from app.agent.tools.executor import ToolExecutionRejected
from app.agent.tools.inventory import ToolInventory, ToolInventoryItem
from app.agent.tools.runtime_state import ToolRuntime, ToolRuntimeState


class FinalInterruptPolicyMiddleware(AgentMiddleware):
    tools = ()

    def __init__(
        self,
        *,
        inventory: ToolInventory,
        read_capabilities: Callable[[], CapabilityRegistry],
        read_runtime: Callable[[], ToolRuntimeState],
        environment: str,
        interrupt_func: Callable[[dict[str, Any]], Any] = interrupt,
    ) -> None:
        self.inventory = inventory
        self.read_capabilities = read_capabilities
        self.read_runtime = read_runtime
        self.environment = environment
        self.interrupt = interrupt_func

    def wrap_tool_call(self, request: ToolCallRequest, handler: Any) -> Any:
        decision_request = self._prepare(request)
        if isinstance(decision_request, ToolMessage):
            return decision_request
        item, capability, runtime, final_policy = decision_request
        if not final_policy.interrupt:
            return handler(request)
        payload = self._payload(request, item, capability, runtime, final_policy)
        decision = self._decision(self.interrupt(payload))
        return self._handle_decision(
            request,
            handler,
            decision,
            item,
            final_policy.allowedDecisions,
        )

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Any) -> Any:
        decision_request = self._prepare(request)
        if isinstance(decision_request, ToolMessage):
            return decision_request
        item, capability, runtime, final_policy = decision_request
        if not final_policy.interrupt:
            return await handler(request)
        payload = self._payload(request, item, capability, runtime, final_policy)
        decision = self._decision(self.interrupt(payload))
        return await self._ahandle_decision(
            request,
            handler,
            decision,
            item,
            final_policy.allowedDecisions,
        )

    def _prepare(
        self,
        request: ToolCallRequest,
    ) -> tuple[ToolInventoryItem, Capability, ToolRuntimeState, Any] | ToolMessage:
        try:
            item = self._inventory(request.state).by_name(request.tool_call["name"])
            capabilities = self.read_capabilities()
            runtime = self.read_runtime()
            capability = capabilities.by_id(item.capabilityId)
            self._revalidate(request, item, capability, runtime)
            final_policy = resolve_final_interrupt_policy(
                FinalInterruptPolicyInput(
                    capability=capability,
                    policy=self._policy(request),
                    environment=self.environment,
                    action=item.action,
                    risks=item.risks,
                    providerInterrupt=self._provider_interrupt(capability),
                    providerProfile=_profile(capability.profiles.get("provider")),
                    resourceProfile=_profile(capability.profiles.get("resource")),
                    runtimeRevision=runtime.revision,
                )
            )
        except (KeyError, ToolExecutionRejected) as error:
            return self._error_message(request, _error_class(error), str(error))
        return item, capability, runtime, final_policy

    def _handle_decision(
        self,
        request: ToolCallRequest,
        handler: Any,
        decision: dict[str, Any],
        item: ToolInventoryItem,
        allowed_decisions: list[str],
    ) -> Any:
        decision_type = decision.get("type")
        if decision_type not in allowed_decisions:
            return self._error_message(request, "invalid_resume", "Unsupported decision.")
        expected_runtime_revision = _expected_runtime_revision(decision)
        if decision_type == "approve":
            revalidated = self._revalidate_latest(
                request,
                item,
                expected_runtime_revision=expected_runtime_revision,
            )
            if revalidated is not None:
                return revalidated
            return handler(request)
        if decision_type == "edit":
            edited = self._edited_request(request, decision)
            if isinstance(edited, ToolMessage):
                return edited
            revalidated = self._revalidate_latest(
                edited,
                item,
                expected_runtime_revision=expected_runtime_revision,
            )
            if revalidated is not None:
                return revalidated
            return handler(edited)
        if decision_type == "reject":
            return self._decision_message(
                request,
                status="error",
                payload={
                    "decision": "reject",
                    "feedback": decision.get("feedback", ""),
                },
            )
        if decision_type == "respond":
            return self._decision_message(
                request,
                status="success",
                payload={
                    "decision": "respond",
                    "response": decision.get("response", ""),
                },
            )
        return self._error_message(request, "invalid_resume", "Unsupported decision.")

    async def _ahandle_decision(
        self,
        request: ToolCallRequest,
        handler: Any,
        decision: dict[str, Any],
        item: ToolInventoryItem,
        allowed_decisions: list[str],
    ) -> Any:
        decision_type = decision.get("type")
        if decision_type not in allowed_decisions:
            return self._error_message(request, "invalid_resume", "Unsupported decision.")
        expected_runtime_revision = _expected_runtime_revision(decision)
        if decision_type == "approve":
            revalidated = self._revalidate_latest(
                request,
                item,
                expected_runtime_revision=expected_runtime_revision,
            )
            if revalidated is not None:
                return revalidated
            return await handler(request)
        if decision_type == "edit":
            edited = self._edited_request(request, decision)
            if isinstance(edited, ToolMessage):
                return edited
            revalidated = self._revalidate_latest(
                edited,
                item,
                expected_runtime_revision=expected_runtime_revision,
            )
            if revalidated is not None:
                return revalidated
            return await handler(edited)
        return self._handle_decision(
            request,
            lambda _: None,
            decision,
            item,
            allowed_decisions,
        )

    def _revalidate_latest(
        self,
        request: ToolCallRequest,
        item: ToolInventoryItem,
        *,
        expected_runtime_revision: int | None = None,
    ) -> ToolMessage | None:
        try:
            capability = self.read_capabilities().by_id(item.capabilityId)
            runtime = self.read_runtime()
            if (
                expected_runtime_revision is not None
                and runtime.revision != expected_runtime_revision
            ):
                return self._error_message(
                    request,
                    "runtime_revision_changed",
                    "Tool runtime state changed after approval was requested.",
                )
            self._revalidate(request, item, capability, runtime)
        except (KeyError, ToolExecutionRejected) as error:
            return self._error_message(request, _error_class(error), str(error))
        return None

    def _revalidate(
        self,
        request: ToolCallRequest,
        item: ToolInventoryItem,
        capability: Capability,
        runtime: ToolRuntimeState,
    ) -> None:
        runtime_tool = _runtime_tool(runtime, item)
        policy = self._policy(request)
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
        if capability.domain not in policy.allowedDomains:
            raise ToolExecutionRejected(
                "policy_blocked",
                f"Capability domain is not allowed: {capability.domain}",
            )
        if item.action not in policy.allowedActions:
            raise ToolExecutionRejected(
                "policy_blocked",
                f"Tool action is not allowed: {item.action}",
            )
        if not set(item.risks).issubset(set(policy.allowedRisks)):
            raise ToolExecutionRejected(
                "policy_blocked",
                f"Tool risks are not allowed: {', '.join(item.risks)}",
            )
        counts = request.state.get("toolCallCounts", {})
        if sum(int(value) for value in counts.values()) >= policy.toolBudget.maxToolCalls:
            raise ToolExecutionRejected("budget_exhausted", "Tool call budget is exhausted.")
        per_tool_limit = policy.toolBudget.maxCallsPerTool.get(item.name)
        if per_tool_limit is not None and int(counts.get(item.name, 0)) >= per_tool_limit:
            raise ToolExecutionRejected(
                "budget_exhausted",
                f"Tool call budget is exhausted for {item.name}.",
            )

    def _payload(
        self,
        request: ToolCallRequest,
        item: ToolInventoryItem,
        capability: Capability,
        runtime: ToolRuntimeState,
        final_policy: Any,
    ) -> dict[str, Any]:
        return {
            "version": 1,
            "interruptId": f"interrupt-{uuid4()}",
            "threadId": str(request.state.get("threadId") or "unknown-thread"),
            "runId": str(request.state.get("runId") or "unknown-run"),
            "toolCallId": str(request.tool_call["id"]),
            "toolName": item.name,
            "capabilityId": item.capabilityId,
            "providerId": item.providerId,
            "action": item.action,
            "risks": item.risks,
            "policyId": request.state.get("policyId", item.capabilityId),
            "policyVersion": request.state.get("policyVersion", 1),
            "allowedDecisions": final_policy.allowedDecisions,
            "requireReason": final_policy.requireReason or "Approval required.",
            "arguments": request.tool_call.get("args") or {},
            "runtimeRevision": runtime.revision,
            "display": {
                "title": f"Approve {item.name}",
                "description": capability.description or "",
            },
        }

    def _decision(self, resume: Any) -> dict[str, Any]:
        if isinstance(resume, dict) and isinstance(resume.get("decisions"), list):
            decision = dict(resume["decisions"][0]) if resume["decisions"] else {}
            if isinstance(resume.get("runtimeRevision"), int):
                decision["_runtimeRevision"] = resume["runtimeRevision"]
            return decision
        return dict(resume) if isinstance(resume, dict) else {}

    def _edited_request(
        self,
        request: ToolCallRequest,
        decision: dict[str, Any],
    ) -> ToolCallRequest | ToolMessage:
        edited = decision.get("edited_action") or decision.get("editedAction")
        if not isinstance(edited, dict):
            return self._error_message(request, "invalid_resume", "Missing edited action.")
        if edited.get("name") != request.tool_call["name"]:
            return self._error_message(request, "invalid_resume", "Edited tool name changed.")
        args = edited.get("args")
        if not isinstance(args, dict):
            return self._error_message(request, "invalid_resume", "Edited args must be an object.")
        schema_error = self._validate_tool_args(request, args)
        if schema_error is not None:
            return self._error_message(request, "validation_error", schema_error)
        return request.override(tool_call={**request.tool_call, "args": args})

    def _validate_tool_args(self, request: ToolCallRequest, args: dict[str, Any]) -> str | None:
        args_schema = getattr(request.tool, "args_schema", None)
        if args_schema is None:
            return None
        try:
            args_schema.model_validate(args)
        except ValidationError as error:
            return str(error)
        return None

    def _provider_interrupt(self, capability: Capability) -> ProviderInterruptConfig | None:
        raw = capability.profiles.get("interrupt")
        if isinstance(raw, ProviderInterruptConfig):
            return raw
        if isinstance(raw, dict):
            return ProviderInterruptConfig.model_validate(raw)
        return None

    def _policy(self, request: ToolCallRequest) -> HarnessPolicy:
        policy = request.state.get("policy")
        if not isinstance(policy, HarnessPolicy):
            raise ToolExecutionRejected("policy_missing", "Harness policy is missing.")
        return policy

    def _inventory(self, state: dict[str, Any]) -> ToolInventory:
        inventory = state.get("inventory")
        return inventory if isinstance(inventory, ToolInventory) else self.inventory

    def _error_message(
        self,
        request: ToolCallRequest,
        error_class: str,
        message: str,
    ) -> ToolMessage:
        return self._decision_message(
            request,
            status="error",
            payload={"errorClass": error_class, "message": message},
        )

    def _decision_message(
        self,
        request: ToolCallRequest,
        *,
        status: str,
        payload: dict[str, Any],
    ) -> ToolMessage:
        return ToolMessage(
            content=json.dumps(payload, ensure_ascii=False),
            tool_call_id=request.tool_call["id"],
            name=request.tool_call["name"],
            status=status,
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


def _error_class(error: BaseException) -> str:
    return error.error_class if isinstance(error, ToolExecutionRejected) else "unexpected_error"


def _profile(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def _expected_runtime_revision(decision: dict[str, Any]) -> int | None:
    revision = decision.get("_runtimeRevision")
    return revision if isinstance(revision, int) else None
