from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any
from uuid import UUID, uuid4

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain.agents.middleware.types import ExtendedModelResponse
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.types import Command, interrupt

from app.agent.params.middleware.approval.gate import (
    ExecutionAttemptRepository,
    ExecutionGate,
    ExecutionGateError,
    ExecutionPermit,
)
from app.agent.params.middleware.approval.grants import (
    ThreadApprovalGrant,
    issue_exact_action_grant,
    matches_thread_grant,
)
from app.agent.params.middleware.approval.normalizer import ActionNormalizer
from app.agent.params.middleware.approval.policy import PermissionPolicy
from app.agent.params.middleware.approval.reviewer import ReviewCallInput, ReviewOutcome, review_calls
from app.agent.params.middleware.approval.state import ApprovalMiddlewareState
from app.agent.params.middleware.approval.types import (
    ActionIdentity,
    ActionNormalizationError,
    NormalizedAction,
    ToolIdentity,
    canonical_hash,
)
from app.agent.params.middleware.runtime import RuntimeMCPRegistry
from app.agent.params.model.environment import ModelEnvironment
from app.agent.run_context import EffectiveRunContext


def _last_ai_message(messages: Sequence[object]) -> AIMessage | None:
    return next((item for item in reversed(messages) if isinstance(item, AIMessage)), None)


def _latest_user_intent(messages: Sequence[object]) -> str:
    for item in reversed(messages):
        if isinstance(item, HumanMessage) and isinstance(item.content, str):
            return item.content
    return ""


def _safe_tool_error(tool_call: Mapping[str, object], category: str) -> ToolMessage:
    return ToolMessage(
        content=category,
        tool_call_id=str(tool_call.get("id", "unknown")),
        name=str(tool_call.get("name", "tool")),
        status="error",
    )


def _action_from_storage(value: object) -> NormalizedAction:
    if not isinstance(value, dict):
        raise ValueError("invalid normalized action")
    identity_value = value.get("toolIdentity")
    identity = None
    if identity_value is not None:
        if not isinstance(identity_value, dict):
            raise ValueError("invalid normalized action")
        identity = ToolIdentity(
            str(identity_value["connectorInstanceId"]), str(identity_value["toolName"])
        )
    return NormalizedAction(
        schema_version=value["schemaVersion"],
        kind=value["kind"],
        tool_name=value["toolName"],
        normalized_payload=value["normalizedPayload"],
        normalized_action_hash=value["normalizedActionHash"],
        risk=value["risk"],
        tool_identity=identity,
    )


class _EmptyRegistryService:
    async def get_registry_for_runtime(self, runtime: object) -> RuntimeMCPRegistry:
        del runtime
        return RuntimeMCPRegistry(tools_by_adapter_name={})

    async def refresh_registry_for_runtime(self, runtime: object) -> RuntimeMCPRegistry:
        return await self.get_registry_for_runtime(runtime)


class ApprovalPolicyMiddleware(AgentMiddleware[ApprovalMiddlewareState, object]):
    """Normalize, decide, checkpoint permits, then gate every exposed tool call."""

    state_schema = ApprovalMiddlewareState

    def __init__(
        self,
        *,
        registry_service: Any | None = None,
        model_environment: ModelEnvironment | None = None,
        reviewer: Any | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self.registry_service = registry_service or _EmptyRegistryService()
        self.reviewer = reviewer
        if self.reviewer is None and model_environment is not None:
            from app.agent.params.middleware.approval.reviewer import create_reviewer

            self.reviewer = create_reviewer(model_environment)
        self.logger = logger or logging.getLogger(__name__)
        self.normalizer = ActionNormalizer()
        self.policy = PermissionPolicy()

    def _effective(self, state: Mapping[str, object]) -> EffectiveRunContext | None:
        value = state.get("effective_run_context")
        if value is None:
            return None
        try:
            return EffectiveRunContext.model_validate(value)
        except Exception:
            return None

    def _identity(self, effective: EffectiveRunContext, tool_call: Mapping[str, object], action: NormalizedAction) -> ActionIdentity:
        call_id = tool_call.get("id")
        if not isinstance(call_id, str) or not call_id:
            raise ActionNormalizationError("ACTION_UNNORMALIZABLE")
        return ActionIdentity(
            logical_run_id=str(effective.logical_run_id),
            thread_id=str(effective.thread_id),
            tool_call_id=call_id,
            project_id=str(effective.project_id),
            workspace_snapshot_id=str(effective.workspace_snapshot_id),
            sandbox_generation=effective.sandbox_generation,
            permission_profile_revision=effective.permission_profile_revision,
            normalized_action_hash=action.normalized_action_hash,
        )

    def _grants(self, state: Mapping[str, object]) -> list[ThreadApprovalGrant]:
        values = state.get("thread_approval_grants")
        if not isinstance(values, list):
            return []
        grants: list[ThreadApprovalGrant] = []
        for value in values:
            try:
                grants.append(ThreadApprovalGrant.from_storage(value))
            except Exception:
                continue
        return grants

    def _matching_grant(
        self,
        *,
        state: Mapping[str, object],
        action: NormalizedAction,
        effective: EffectiveRunContext,
    ) -> ThreadApprovalGrant | None:
        matches = [
            grant
            for grant in self._grants(state)
            if matches_thread_grant(grant=grant, action=action, effective=effective)
        ]
        return matches[0] if len(matches) == 1 else None

    def _evaluation(
        self,
        *,
        tool_call: Mapping[str, object],
        action: NormalizedAction | None,
        identity: ActionIdentity | None,
        route: str,
        reason_code: str,
    ) -> dict[str, object]:
        return {
            "toolCallId": tool_call.get("id"),
            "toolName": tool_call.get("name"),
            "action": None if action is None else action.storage_value(),
            "identity": None if identity is None else identity.storage_value(),
            "route": route,
            "reasonCode": reason_code,
        }

    @staticmethod
    def _permit_value(permit: ExecutionPermit) -> dict[str, object]:
        return permit.model_dump(mode="json")

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse | ExtendedModelResponse:
        response = await handler(request)
        ai_message = _last_ai_message(response.result)
        if ai_message is None or not ai_message.tool_calls:
            return response
        effective = self._effective(request.state)
        registry = await self.registry_service.get_registry_for_runtime(request.runtime)
        evaluations: list[dict[str, object]] = []
        pending: list[dict[str, object]] = []
        permits: list[dict[str, object]] = []
        review_inputs: list[ReviewCallInput] = []
        review_evaluations: list[dict[str, object]] = []
        seen_ids: set[str] = set()
        for tool_call in ai_message.tool_calls:
            if not isinstance(tool_call, dict):
                continue
            call_id = tool_call.get("id")
            if not isinstance(call_id, str) or not call_id or call_id in seen_ids or effective is None:
                evaluations.append(
                    self._evaluation(
                        tool_call=tool_call,
                        action=None,
                        identity=None,
                        route="deny",
                        reason_code="ACTION_UNNORMALIZABLE",
                    )
                )
                continue
            seen_ids.add(call_id)
            try:
                action = self.normalizer.normalize(
                    tool_call,
                    mcp_registry=registry,
                    network_mode=effective.sandbox_network_mode,
                )
                identity = self._identity(effective, tool_call, action)
            except (ActionNormalizationError, ValueError):
                evaluations.append(
                    self._evaluation(
                        tool_call=tool_call,
                        action=None,
                        identity=None,
                        route="deny",
                        reason_code="ACTION_UNNORMALIZABLE",
                    )
                )
                continue
            decision = self.policy.evaluate(
                profile=effective.permission_profile,
                action=action,
                effective=effective,
                matching_grant=self._matching_grant(
                    state=request.state, action=action, effective=effective
                ),
            )
            evaluation = self._evaluation(
                tool_call=tool_call,
                action=action,
                identity=identity,
                route=decision.route,
                reason_code=decision.reason_code,
            )
            evaluations.append(evaluation)
            if decision.route == "allow":
                permits.append(
                    self._permit_value(ExecutionPermit.issue(permit_id=uuid4(), identity=identity))
                )
            elif decision.route == "human":
                pending.append(evaluation)
            elif decision.route == "review":
                review_evaluations.append(evaluation)
                review_inputs.append(
                    ReviewCallInput(
                        user_intent=_latest_user_intent(request.state.get("messages") or []),
                        project_display_name=str(effective.project_id),
                        normalized_action=action.storage_value(),
                        action_identity=identity,
                    )
                )
        review_attempts: list[dict[str, object]] = []
        if review_inputs:
            outcomes = (
                await review_calls(review_inputs, reviewer=self.reviewer)
                if self.reviewer is not None
                else [
                    ReviewOutcome(
                        attempt_id=item.attempt_id,
                        action_identity=item.action_identity,
                        status="failed",
                        risk_codes=("REVIEW_FAILURE",),
                        safe_reason="Automatic review unavailable.",
                    )
                    for item in review_inputs
                ]
            )
            for evaluation, outcome in zip(review_evaluations, outcomes, strict=True):
                review_attempts.append(
                    {
                        "attemptId": str(outcome.attempt_id),
                        "identity": outcome.action_identity.storage_value(),
                        "status": outcome.status,
                        "riskCodes": list(outcome.risk_codes),
                        "safeReason": outcome.safe_reason,
                    }
                )
                evaluation["reviewStatus"] = outcome.status
                if outcome.status == "approved":
                    evaluation["route"] = "allow"
                    permits.append(
                        self._permit_value(
                            ExecutionPermit.issue(
                                permit_id=uuid4(), identity=outcome.action_identity
                            )
                        )
                    )
                else:
                    evaluation["route"] = "deny"
                    evaluation["reasonCode"] = "AUTOMATIC_REVIEW_" + outcome.status.upper()
        return ExtendedModelResponse(
            model_response=response,
            command=Command(
                update={
                    "pending_permission_actions": pending,
                    "permission_evaluations": evaluations,
                    "execution_permits": permits,
                    "review_attempts": review_attempts,
                }
            ),
        )

    def _human_response(
        self, response: object, pending: Sequence[dict[str, object]]
    ) -> list[tuple[dict[str, object], str]]:
        if not isinstance(response, dict) or set(response) != {"decisions"}:
            raise ValueError("invalid human approval response")
        decisions = response["decisions"]
        if not isinstance(decisions, list) or len(decisions) != len(pending):
            raise ValueError("invalid human approval response")
        expected = {item.get("toolCallId") for item in pending}
        resolved: list[tuple[dict[str, object], str]] = []
        received: set[object] = set()
        for decision in decisions:
            if not isinstance(decision, dict) or set(decision) != {"toolCallId", "decision"}:
                raise ValueError("invalid human approval response")
            call_id, choice = decision.get("toolCallId"), decision.get("decision")
            if call_id not in expected or call_id in received or choice not in {"deny", "once", "thread"}:
                raise ValueError("invalid human approval response")
            received.add(call_id)
            matched = next(item for item in pending if item.get("toolCallId") == call_id)
            resolved.append((matched, choice))
        return resolved

    async def aafter_model(
        self, state: ApprovalMiddlewareState, runtime: Any
    ) -> dict[str, Any] | None:
        pending = state.get("pending_permission_actions") or []
        if not isinstance(pending, list) or not pending:
            return None
        safe_payload = {
            "schemaVersion": 1,
            "actions": [
                {
                    "toolCallId": item.get("toolCallId"),
                    "toolName": item.get("toolName"),
                    "reasonCode": item.get("reasonCode"),
                }
                for item in pending
                if isinstance(item, dict)
            ],
        }
        try:
            resolved = self._human_response(interrupt(safe_payload), pending)
        except ValueError:
            return {"pending_permission_actions": [], "execution_permits": []}
        permits: list[dict[str, object]] = []
        grants = [item for item in state.get("thread_approval_grants") or [] if isinstance(item, dict)]
        effective = self._effective(state)
        if effective is None:
            return {"pending_permission_actions": [], "execution_permits": []}
        for item, decision in resolved:
            if decision == "deny":
                continue
            try:
                identity = ActionIdentity.from_storage(item.get("identity"))
                action = _action_from_storage(item.get("action"))
            except Exception:
                continue
            permits.append(self._permit_value(ExecutionPermit.issue(permit_id=uuid4(), identity=identity)))
            if decision == "thread":
                source_interrupt_id = canonical_hash(
                    {"identity": identity.storage_value(), "action": action.normalized_action_hash}
                )
                grant = issue_exact_action_grant(
                    source_interrupt_id=source_interrupt_id, action=action, effective=effective
                )
                if not any(
                    entry.get("sourceInterruptId") == source_interrupt_id
                    for entry in grants
                ):
                    grants.append(grant.storage_value())
        return {
            "pending_permission_actions": [],
            "execution_permits": permits,
            "thread_approval_grants": grants,
        }

    def _permit_for(self, state: Mapping[str, object], identity: ActionIdentity) -> ExecutionPermit | None:
        values = state.get("execution_permits")
        if not isinstance(values, list):
            return None
        matched: list[ExecutionPermit] = []
        for value in values:
            try:
                permit = ExecutionPermit.model_validate(value)
            except Exception:
                continue
            if permit.matches(identity):
                matched.append(permit)
        return matched[0] if len(matched) == 1 else None

    async def awrap_tool_call(
        self, request: Any, handler: Callable[[Any], Awaitable[Any]]
    ) -> Any:
        tool_call = request.tool_call
        if not isinstance(tool_call, dict):
            return _safe_tool_error({}, "PERMISSION_REVIEW_REQUIRED")
        effective = self._effective(request.state)
        if effective is None:
            return _safe_tool_error(tool_call, "PERMISSION_REVIEW_REQUIRED")
        registry = await self.registry_service.refresh_registry_for_runtime(request.runtime)
        try:
            action = self.normalizer.normalize(
                tool_call,
                mcp_registry=registry,
                network_mode=effective.sandbox_network_mode,
            )
            identity = self._identity(effective, tool_call, action)
        except (ActionNormalizationError, ValueError):
            return _safe_tool_error(tool_call, "PERMISSION_REVIEW_REQUIRED")
        permit = self._permit_for(request.state, identity)
        if permit is None:
            return _safe_tool_error(tool_call, "PERMISSION_REVIEW_REQUIRED")
        try:
            return await ExecutionGate(ExecutionAttemptRepository(request.runtime.store)).dispatch(
                action=action,
                identity=identity,
                permit=permit,
                handler=lambda: handler(request),
            )
        except ExecutionGateError as error:
            return _safe_tool_error(tool_call, error.category)
