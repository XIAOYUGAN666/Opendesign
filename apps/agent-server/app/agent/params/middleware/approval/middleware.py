from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any

from langchain.agents.middleware import (
    AgentMiddleware,
    HumanInTheLoopMiddleware,
    ModelRequest,
    ModelResponse,
)
from langchain.agents.middleware.types import ExtendedModelResponse
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.types import Command

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.middleware.approval.hitl import build_batch_hitl_configs
from app.agent.params.middleware.approval.policy import (
    ApprovalCandidate,
    PolicyInputs,
    deterministic_route,
    effective_tool_policy,
    is_reserved_action,
    reduce_approval_candidates,
)
from app.agent.params.middleware.approval.reviewer import (
    ReviewCallInput,
    create_reviewer,
    review_calls,
)
from app.agent.params.middleware.approval.state import ApprovalMiddlewareState
from app.agent.params.middleware.approval.store_repository import ApprovalStoreRepository
from app.agent.params.middleware.approval.types import (
    ApprovalEvaluation,
    HumanApprovalResolution,
    ToolIdentity,
)
from app.agent.params.middleware.runtime_context import coerce_runtime_context
from app.agent.params.middleware.runtime_mcp import (
    RuntimeMCPRegistry,
    RuntimeMCPToolEntry,
    RuntimeMCPToolsMiddleware,
)
from app.agent.params.model.environment import ModelEnvironment


CONTROL_PLANE_CONNECTOR_ID = "opendesign_control_plane"


def _tool_call_id(tool_call: Mapping[str, Any]) -> str | None:
    value = tool_call.get("id")
    return value if isinstance(value, str) and value else None


def _tool_call_name(tool_call: Mapping[str, Any]) -> str | None:
    value = tool_call.get("name")
    return value if isinstance(value, str) and value else None


def _last_ai_message(messages: Sequence[object]) -> AIMessage | None:
    return next((message for message in reversed(messages) if isinstance(message, AIMessage)), None)


def _latest_user_intent(messages: Sequence[object]) -> str:
    for message in reversed(messages):
        if isinstance(message, HumanMessage) and isinstance(message.content, str):
            return message.content
    return ""


def _replace_evaluations(
    prior: Sequence[ApprovalEvaluation],
    incoming: Sequence[ApprovalEvaluation],
) -> list[ApprovalEvaluation]:
    updates = {evaluation["tool_call_id"]: evaluation for evaluation in incoming}
    merged = [
        evaluation
        for evaluation in prior
        if evaluation.get("tool_call_id") not in updates
    ]
    merged.extend(incoming)
    return merged


def _replace_resolutions(
    prior: Sequence[HumanApprovalResolution],
    incoming: Sequence[HumanApprovalResolution],
) -> list[HumanApprovalResolution]:
    updates = {resolution["tool_call_id"]: resolution for resolution in incoming}
    merged = [
        resolution
        for resolution in prior
        if resolution.get("tool_call_id") not in updates
    ]
    merged.extend(incoming)
    return merged


def _safe_tool_error(tool_call: Mapping[str, Any], message: str) -> ToolMessage:
    return ToolMessage(
        content=message,
        tool_call_id=str(tool_call.get("id", "unknown")),
        name=str(tool_call.get("name", "tool")),
        status="error",
    )


class ApprovalPolicyMiddleware(
    AgentMiddleware[ApprovalMiddlewareState, AgentRuntimeContext]
):
    """Approval policy seam around top-level runtime-discovered tools only."""

    state_schema = ApprovalMiddlewareState

    def __init__(
        self,
        *,
        registry_service: RuntimeMCPToolsMiddleware,
        model_environment: ModelEnvironment | None = None,
        reviewer: Any | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self.registry_service = registry_service
        self.reviewer = reviewer or (
            create_reviewer(model_environment) if model_environment is not None else None
        )
        self.logger = logger or logging.getLogger(__name__)

    def _store(self, runtime: Any) -> ApprovalStoreRepository:
        return ApprovalStoreRepository(getattr(runtime, "store", None))

    async def abefore_agent(
        self,
        state: ApprovalMiddlewareState,
        runtime: Any,
    ) -> dict[str, Any]:
        context = coerce_runtime_context(getattr(runtime, "context", None))
        if context.approval_mode is not None:
            mode = context.approval_mode
        elif state.get("task_approval_mode") is not None:
            mode = state["task_approval_mode"]
        else:
            mode = (await self._store(runtime).try_get_default_mode()).mode
        return {
            "task_approval_mode": mode,
            "active_run_approval_mode": mode,
            "auto_review_failure_streak": 0,
            "auto_degraded": False,
        }

    def _mode(self, state: Mapping[str, Any], runtime: Any) -> str:
        mode = state.get("active_run_approval_mode")
        if mode in {"manual", "auto", "skip"}:
            return mode
        context = coerce_runtime_context(getattr(runtime, "context", None))
        return context.approval_mode or "auto"

    def _reserved_tools(self, tools: Sequence[BaseTool]) -> dict[str, BaseTool]:
        return {
            str(tool.name): tool
            for tool in tools
            if is_reserved_action(tool) and isinstance(getattr(tool, "name", None), str)
        }

    async def _candidates_for_response(
        self,
        *,
        tool_calls: Sequence[Mapping[str, Any]],
        registry: RuntimeMCPRegistry,
        reserved_tools: Mapping[str, BaseTool],
        state: Mapping[str, Any],
        runtime: Any,
    ) -> tuple[list[ApprovalCandidate], list[ReviewCallInput]]:
        candidates: list[ApprovalCandidate] = []
        review_inputs: list[ReviewCallInput] = []
        store = self._store(runtime)
        mode = self._mode(state, runtime)
        grants = state.get("task_approval_grants") or []
        user_intent = _latest_user_intent(state.get("messages") or [])

        for tool_call in tool_calls:
            call_id = _tool_call_id(tool_call)
            name = _tool_call_name(tool_call)
            if call_id is None or name is None:
                continue
            entry = registry.tools_by_adapter_name.get(name)
            if entry is not None:
                identity = entry.identity
                policy_read = await store.try_get_tool_policy(identity)
                policy = effective_tool_policy(
                    policy_read.policy,
                    store_available=policy_read.available,
                )
                has_grant = any(
                    grant.get("connector_instance_id") == identity.connector_instance_id
                    and grant.get("tool_name") == identity.tool_name
                    for grant in grants
                    if isinstance(grant, dict)
                )
                route = deterministic_route(
                    PolicyInputs(
                        connector_available=True,
                        tool_policy=policy,
                        reserved_action=False,
                        mode=mode,
                        has_task_grant=has_grant,
                        risk=entry.risk,
                        auto_degraded=bool(state.get("auto_degraded", False)),
                    )
                )
                candidate = ApprovalCandidate(
                    tool_call_id=call_id,
                    connector_instance_id=identity.connector_instance_id,
                    tool_name=identity.tool_name,
                    adapter_tool_name=entry.adapter_tool_name,
                    mode=mode,
                    risk=entry.risk,
                    reserved_action=False,
                    route=route,
                )
                candidates.append(candidate)
                if route.kind == "review":
                    annotations = entry.metadata.get("annotations")
                    review_inputs.append(
                        ReviewCallInput(
                            user_intent=user_intent,
                            connector_instance_id=identity.connector_instance_id,
                            connector_display_name=identity.connector_instance_id,
                            native_tool_name=identity.tool_name,
                            description=getattr(entry.tool, "description", None),
                            annotations=annotations if isinstance(annotations, dict) else {},
                            args=tool_call.get("args", {}),
                        )
                    )
                continue

            reserved_tool = reserved_tools.get(name)
            if reserved_tool is None:
                continue
            route = deterministic_route(
                PolicyInputs(
                    connector_available=True,
                    tool_policy="ask",
                    reserved_action=True,
                    mode=mode,
                    has_task_grant=False,
                    risk="unknown",
                    auto_degraded=bool(state.get("auto_degraded", False)),
                )
            )
            candidates.append(
                ApprovalCandidate(
                    tool_call_id=call_id,
                    connector_instance_id=CONTROL_PLANE_CONNECTOR_ID,
                    tool_name=name,
                    adapter_tool_name=name,
                    mode=mode,
                    risk="unknown",
                    reserved_action=True,
                    route=route,
                )
            )
        return candidates, review_inputs

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse | ExtendedModelResponse:
        response = await handler(request)
        ai_message = _last_ai_message(response.result)
        if ai_message is None or not ai_message.tool_calls:
            return response
        registry = await self.registry_service.get_registry_for_runtime(request.runtime)
        reserved_tools = self._reserved_tools(request.tools)
        candidates, review_inputs = await self._candidates_for_response(
            tool_calls=ai_message.tool_calls,
            registry=registry,
            reserved_tools=reserved_tools,
            state=request.state,
            runtime=request.runtime,
        )
        if not candidates:
            return response
        reviewer_results: list[object] = []
        if review_inputs:
            reviewer_results = (
                await review_calls(review_inputs, reviewer=self.reviewer)
                if self.reviewer is not None
                else []
            )
        reduction = reduce_approval_candidates(
            candidates,
            reviewer_results,
            prior_auto_review_failure_streak=int(
                request.state.get("auto_review_failure_streak", 0)
            ),
            prior_auto_degraded=bool(request.state.get("auto_degraded", False)),
        )
        return ExtendedModelResponse(
            model_response=response,
            command=Command(
                update={
                    "approval_evaluations": _replace_evaluations(
                        request.state.get("approval_evaluations") or [],
                        reduction.evaluations,
                    ),
                    "auto_review_failure_streak": reduction.auto_review_failure_streak,
                    "auto_degraded": reduction.auto_degraded,
                }
            ),
        )

    def _reserved_names_from_state(self, state: Mapping[str, Any]) -> set[str]:
        # A name is trusted only if a persisted evaluation identifies it as control-plane.
        return {
            evaluation["adapter_tool_name"]
            for evaluation in state.get("approval_evaluations") or []
            if isinstance(evaluation, dict)
            and evaluation.get("reserved_action") is True
            and evaluation.get("connector_instance_id") == CONTROL_PLANE_CONNECTOR_ID
        }

    async def aafter_model(
        self,
        state: ApprovalMiddlewareState,
        runtime: Any,
    ) -> dict[str, Any] | None:
        messages = state.get("messages") or []
        last_ai_message = _last_ai_message(messages)
        if last_ai_message is None or not last_ai_message.tool_calls:
            return None
        registry = await self.registry_service.get_registry_for_runtime(runtime)
        configs = build_batch_hitl_configs(
            tool_calls=last_ai_message.tool_calls,
            evaluations=state.get("approval_evaluations") or [],
            registry=registry,
            reserved_tool_names=self._reserved_names_from_state(state),
        )
        if not configs:
            return None
        current_call_ids = {
            call_id
            for tool_call in last_ai_message.tool_calls
            if (call_id := _tool_call_id(tool_call)) is not None
        }
        human_ids = {
            evaluation["tool_call_id"]
            for evaluation in state.get("approval_evaluations") or []
            if isinstance(evaluation, dict)
            and evaluation.get("outcome") == "human_required"
            and evaluation.get("adapter_tool_name") in configs
            and evaluation.get("tool_call_id") in current_call_ids
        }
        official_update = await HumanInTheLoopMiddleware(
            interrupt_on=configs
        ).aafter_model(state, runtime)
        if official_update is None:
            return None
        rejected_ids = {
            str(message.tool_call_id)
            for message in official_update.get("messages", [])
            if isinstance(message, ToolMessage)
            and message.status == "error"
            and str(message.tool_call_id) in human_ids
        }
        resolutions: list[HumanApprovalResolution] = [
            {
                "tool_call_id": call_id,
                "decision": "reject" if call_id in rejected_ids else "approve",
            }
            for call_id in human_ids
        ]
        return {
            **official_update,
            "human_approval_resolutions": _replace_resolutions(
                state.get("human_approval_resolutions") or [], resolutions
            ),
        }

    def _matching_evaluation(
        self,
        *,
        state: Mapping[str, Any],
        tool_call: Mapping[str, Any],
    ) -> ApprovalEvaluation | None:
        call_id = _tool_call_id(tool_call)
        name = _tool_call_name(tool_call)
        matches = [
            evaluation
            for evaluation in state.get("approval_evaluations") or []
            if isinstance(evaluation, dict)
            and evaluation.get("tool_call_id") == call_id
            and evaluation.get("adapter_tool_name") == name
        ]
        return matches[0] if len(matches) == 1 else None

    async def awrap_tool_call(self, request: Any, handler: Callable[[Any], Awaitable[Any]]) -> Any:
        tool_call = request.tool_call
        state = request.state
        name = _tool_call_name(tool_call)
        if name is None:
            return _safe_tool_error(tool_call, "Tool approval state is unavailable.")
        registry = await self.registry_service.refresh_registry_for_runtime(request.runtime)
        entry = registry.tools_by_adapter_name.get(name)
        reserved = request.tool if request.tool is not None and is_reserved_action(request.tool) else None
        evaluation = self._matching_evaluation(state=state, tool_call=tool_call)
        if entry is None and reserved is None:
            if evaluation is not None and evaluation.get("connector_instance_id") != CONTROL_PLANE_CONNECTOR_ID:
                return _safe_tool_error(tool_call, "Connector is unavailable.")
            return await handler(request)
        if evaluation is None:
            return _safe_tool_error(tool_call, "Tool approval state is unavailable.")
        if entry is not None:
            if (
                evaluation.get("connector_instance_id") != entry.identity.connector_instance_id
                or evaluation.get("tool_name") != entry.identity.tool_name
                or evaluation.get("reserved_action") is not False
            ):
                return _safe_tool_error(tool_call, "Tool approval state is unavailable.")
            policy_read = await self._store(request.runtime).try_get_tool_policy(entry.identity)
            if effective_tool_policy(policy_read.policy, store_available=policy_read.available) == "block":
                return _safe_tool_error(tool_call, "This tool is blocked.")
        elif evaluation.get("connector_instance_id") != CONTROL_PLANE_CONNECTOR_ID or evaluation.get("reserved_action") is not True:
            return _safe_tool_error(tool_call, "Tool approval state is unavailable.")

        outcome = evaluation.get("outcome")
        if outcome in {"blocked", "auto_deny"}:
            return _safe_tool_error(tool_call, "Tool execution was not approved.")
        if outcome == "auto_allow":
            return await handler(request)
        if outcome == "human_required":
            call_id = _tool_call_id(tool_call)
            resolutions = [
                resolution
                for resolution in state.get("human_approval_resolutions") or []
                if isinstance(resolution, dict) and resolution.get("tool_call_id") == call_id
            ]
            if len(resolutions) == 1 and resolutions[0].get("decision") == "approve":
                return await handler(request)
        return _safe_tool_error(tool_call, "Tool execution was not approved.")
