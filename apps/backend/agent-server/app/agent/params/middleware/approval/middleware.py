from __future__ import annotations

import logging
import re
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any
from uuid import UUID, uuid4

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain.agents.middleware.types import ExtendedModelResponse
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.types import Command
from langchain.agents.middleware import HumanInTheLoopMiddleware
from pydantic import ValidationError

from app.agent.params.middleware.approval.gate import (
    ExecutionAttemptRepository,
    ExecutionGate,
    ExecutionGateError,
    ExecutionPermit,
)
from app.agent.params.middleware.approval.grants import (
    GrantDescriptor,
    ThreadApprovalGrant,
    matches_thread_grant,
)
from app.agent.params.middleware.approval.interrupts import (
    ApprovalActionRequest,
    build_approval_action,
)
from app.agent.params.middleware.approval.normalizer import ActionNormalizer
from app.agent.params.middleware.approval.policy import PermissionPolicy
from app.agent.params.middleware.approval.presentation import safe_display_for
from app.agent.params.middleware.approval.web_dispatch import bind_web_dispatch, handoff_web_dispatch_tool
from app.agent.params.middleware.approval.reviewer import (
    ReviewCallInput,
    ReviewOutcome,
    review_calls,
)
from app.agent.params.middleware.approval.state import ApprovalMiddlewareState
from app.agent.params.middleware.approval.types import (
    ActionIdentity,
    ActionNormalizationError,
    NormalizedAction,
)
from app.agent.plugin_runtime.catalog import PluginToolCatalog
from app.agent.plugin_runtime.execution_gate import PluginAdmissionError
from app.agent.plugin_runtime.registry import PluginRuntimeError
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.tools.client import WebToolError
from app.agent.params.tools.environment import ToolEnvironment, load_tool_environment
from app.agent.run_context import EffectiveRunContext


def _last_ai_message(messages: Sequence[object]) -> AIMessage | None:
    return next(
        (item for item in reversed(messages) if isinstance(item, AIMessage)), None
    )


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


class _EmptyRegistryService:
    async def get_registry_for_runtime(self, runtime: object) -> PluginToolCatalog:
        del runtime
        return PluginToolCatalog(tools_by_adapter_name={})

    async def refresh_registry_for_runtime(self, runtime: object) -> PluginToolCatalog:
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
        workspace_scope: object | None = None,
        tool_environment: ToolEnvironment | None = None,
    ) -> None:
        self.registry_service = registry_service or _EmptyRegistryService()
        self.reviewer = reviewer
        self.workspace_scope = workspace_scope
        self.tool_environment = tool_environment or load_tool_environment()
        if self.reviewer is None and model_environment is not None:
            from app.agent.params.middleware.approval.reviewer import create_reviewer

            self.reviewer = create_reviewer(model_environment)
        self.logger = logger or logging.getLogger(__name__)
        self.normalizer = ActionNormalizer()
        self.policy = PermissionPolicy()
        # The factory has already resolved this run's MCP catalog. Unknown tools
        # cannot acquire a permit; live identity is checked again before dispatch.
        names = {
            "execute",
            "web_search",
            "web_fetch",
            *getattr(self.registry_service, "tools_by_adapter_name", {}),
        }
        self.hitl = HumanInTheLoopMiddleware(
            interrupt_on={
                name: {
                    "allowed_decisions": ["approve", "reject"],
                    "when": lambda request: any(
                        item.get("toolCallId") == request.tool_call.get("id")
                        for item in request.state.get("pending_permission_actions", [])
                    ),
                    "description": lambda call, _state, _runtime: call["args"][
                        "reason"
                    ],
                }
                for name in names
            }
        )

    def _web_preflight(self, tool_call: Mapping[str, object], effective: EffectiveRunContext, state: Mapping[str, Any]) -> None:
        if tool_call.get("name") not in {"web_search", "web_fetch"}:
            return
        if not effective.web_access_enabled:
            raise ActionNormalizationError("WEB_ACCESS_DISABLED")
        args = tool_call.get("args")
        ip = args.get("localization") if isinstance(args, dict) else None
        if ip is not None:
            latest = next(
                (message for message in reversed(state.get("messages", []))
                 if isinstance(message, HumanMessage) and not message.additional_kwargs.get("lc_source")),
                None,
            )
            if not isinstance(ip, str) or latest is None:
                raise ActionNormalizationError("invalid_parameters")
            blocks = latest.content if isinstance(latest.content, list) else [{"text": latest.content}]
            supplied = any(
                isinstance(block, dict) and isinstance(block.get("text"), str)
                and re.search(r"(?<![\w.:])" + re.escape(ip) + r"(?![\w:]|\.\d)", block["text"])
                for block in blocks
            )
            if not supplied:
                raise ActionNormalizationError("invalid_parameters")

    def _web_credentials(self, action: NormalizedAction) -> None:
        if action.kind != "web_read":
            return
        key = self.tool_environment.deepseek_search_api_key
        if key is None or not key.get_secret_value().strip():
            raise ActionNormalizationError("not_configured")

    def _effective(self, state: Mapping[str, object]) -> EffectiveRunContext | None:
        value = state.get("effective_run_context")
        if value is None:
            return None
        try:
            return EffectiveRunContext.model_validate(value)
        except Exception:
            return None

    def _identity(
        self,
        effective: EffectiveRunContext,
        tool_call: Mapping[str, object],
        action: NormalizedAction,
    ) -> ActionIdentity:
        call_id = tool_call.get("id")
        if not isinstance(call_id, str) or not call_id:
            raise ActionNormalizationError("ACTION_UNNORMALIZABLE")
        return ActionIdentity(
            logical_run_id=str(effective.logical_run_id),
            thread_id=str(effective.thread_id),
            tool_call_id=call_id,
            workspace_id=str(effective.workspace_id),
            workspace_binding_version=effective.workspace_binding_version,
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
        grant_descriptor: GrantDescriptor | None = None,
    ) -> dict[str, object]:
        return {
            "toolCallId": tool_call.get("id"),
            "toolName": tool_call.get("name"),
            "action": None if action is None else action.storage_value(),
            "identity": None if identity is None else identity.storage_value(),
            "route": route,
            "reasonCode": reason_code,
            "grantDescriptor": (
                None
                if grant_descriptor is None
                else grant_descriptor.model_dump(mode="json")
            ),
        }

    @staticmethod
    def _permit_value(permit: ExecutionPermit) -> dict[str, object]:
        return permit.model_dump(mode="json")

    @staticmethod
    def _scope_registry(registry: PluginToolCatalog, effective: EffectiveRunContext | None) -> PluginToolCatalog:
        if not any(getattr(entry, "plugin_identity", None) is not None
                   for entry in registry.tools_by_adapter_name.values()):
            return registry
        from app.agent.plugin_runtime.run_scope import resolve_logical_scope
        if effective is None or effective.plugin_scope_ref is None:
            raise PluginRuntimeError("scopeUnavailable")
        scope = resolve_logical_scope(effective.plugin_scope_ref, effective.thread_id)
        if scope.logical_run_id != effective.logical_run_id:
            raise PluginRuntimeError("scopeUnavailable")
        return registry.for_scope(scope)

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
        try:
            registry = self._scope_registry(registry, effective)
        except PluginRuntimeError as error:
            category = error.category if error.category in {
                "scopeUnavailable", "capabilityDrift", "toolIdentityMismatch", "toolBlocked",
            } else "scopeUnavailable"
            self.logger.warning("permission evaluation denied stage=scope category=%s", category)
            registry = PluginToolCatalog()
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
            if (
                not isinstance(call_id, str)
                or not call_id
                or call_id in seen_ids
                or effective is None
            ):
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
                self._web_preflight(tool_call, effective, request.state)
                action = self.normalizer.normalize(
                    tool_call,
                    mcp_registry=registry,
                    network_mode=effective.sandbox_network_mode,
                )
                self._web_credentials(action)
                identity = self._identity(effective, tool_call, action)
            except (ActionNormalizationError, ValueError) as error:
                category = error.category if isinstance(error, ActionNormalizationError) and error.category in {
                    "ACTION_UNREGISTERED", "ACTION_ARGUMENTS_INVALID", "ACTION_PATH_INVALID", "ACTION_UNNORMALIZABLE",
                    "WEB_ACCESS_DISABLED", "not_configured", "invalid_parameters", "url_not_allowed",
                } else "ACTION_UNNORMALIZABLE"
                self.logger.warning("permission evaluation denied stage=normalization category=%s", category)
                evaluations.append(
                    self._evaluation(
                        tool_call=tool_call,
                        action=None,
                        identity=None,
                        route="deny",
                        reason_code=category if tool_call.get("name") in {"web_search", "web_fetch"} else "ACTION_UNNORMALIZABLE",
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
                grant_descriptor=decision.grant_descriptor,
            )
            evaluations.append(evaluation)
            if decision.route == "allow":
                permits.append(
                    self._permit_value(
                        ExecutionPermit.issue(permit_id=uuid4(), identity=identity)
                    )
                )
            elif decision.route == "human":
                public_action = build_approval_action(
                    tool_call=tool_call,
                    action=action,
                    reason_code=decision.reason_code,
                    grant_descriptor=decision.grant_descriptor,
                    effective=effective,
                )
                if "once" not in public_action.allowed_options:
                    evaluation["route"] = "deny"
                    evaluation["reasonCode"] = "APPROVAL_DISPLAY_UNAVAILABLE"
                    continue
                pending.append(
                    {
                        **evaluation,
                        "publicAction": public_action.model_dump(mode="json"),
                    }
                )
            elif decision.route == "review":
                review_action = action.storage_value()
                if action.kind == "web_read":
                    display = safe_display_for(tool_call=tool_call, action=action)
                    if display is None:
                        evaluation["route"] = "deny"
                        evaluation["reasonCode"] = "APPROVAL_DISPLAY_UNAVAILABLE"
                        continue
                    review_action = {
                        "kind": action.kind, "toolName": action.tool_name,
                        "normalizedActionHash": action.normalized_action_hash,
                        "provider": "deepseek", "operation": action.normalized_payload["operation"],
                        "display": display.model_dump(mode="json"),
                    }
                review_evaluations.append(evaluation)
                review_inputs.append(
                    ReviewCallInput(
                        user_intent=_latest_user_intent(
                            request.state.get("messages") or []
                        ),
                        workspace_display_name=str(effective.workspace_id),
                        normalized_action=review_action,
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
                    evaluation["reasonCode"] = (
                        "AUTOMATIC_REVIEW_" + outcome.status.upper()
                    )
        update: dict[str, object] = {
            "pending_permission_actions": pending,
            "permission_evaluations": evaluations,
            "execution_permits": permits,
            "review_attempts": review_attempts,
        }
        if pending:
            reference = None
            seal_pending_draft = getattr(self.workspace_scope, "seal_pending_draft", None)
            if callable(seal_pending_draft):
                reference = await seal_pending_draft(str(uuid4()))
            storage_value = getattr(reference, "storage_value", None)
            if reference is not None and not callable(storage_value):
                raise ValueError("PERMISSION_REVIEW_REQUIRED")
            update["workspace_draft"] = (
                storage_value() if callable(storage_value) else None
            )
            # Lazy workspace admission refreshes the existing run scope, while
            # tool request state is only a request-local view. Publish that
            # same authority together with its sealed draft before HITL pauses.
            refreshed = getattr(self.workspace_scope, "effective_run_context", None)
            if refreshed is not None:
                update["effective_run_context"] = EffectiveRunContext.model_validate(
                    refreshed
                ).storage_value()
        return ExtendedModelResponse(
            model_response=response,
            command=Command(update=update),
        )

    async def aafter_model(
        self, state: ApprovalMiddlewareState, runtime: Any
    ) -> dict[str, Any] | None:
        pending = state.get("pending_permission_actions") or []
        if not pending:
            return None
        message = _last_ai_message(state.get("messages") or [])
        if message is None:
            raise ValueError("PERMISSION_REVIEW_REQUIRED")
        originals = {call["id"]: call for call in message.tool_calls}
        public = {}
        review_config = dict(self.hitl.interrupt_on)
        for item in pending:
            action = ApprovalActionRequest.model_validate(item["publicAction"])
            call = originals.get(action.tool_call_id)
            identity = ActionIdentity.from_storage(item["identity"])
            if call is None or identity.normalized_action_hash != action.action_hash:
                raise ValueError("PERMISSION_REVIEW_REQUIRED")
            # A disconnected tool still permits rejecting its old pending call.
            # Adding it to review configuration grants no execution permission;
            # dispatch must resolve and re-normalize the live catalog separately.
            review_config.setdefault(call["name"], self.hitl.interrupt_on["execute"])
            public[action.tool_call_id] = action.model_dump(mode="json")
        # HITL owns interrupt(), ordered decisions and rejection messages. Its
        # public hook receives a copy so original arguments never enter the
        # interrupt payload and the checkpoint's original message is untouched.
        view = message.model_copy(deep=True)
        view.tool_calls = [
            {**call, "args": public.get(call["id"], call["args"])}
            for call in message.tool_calls
        ]
        result = await HumanInTheLoopMiddleware(
            interrupt_on=review_config
        ).aafter_model({**state, "messages": [view]}, runtime)
        if result is None:
            raise ValueError("PERMISSION_REVIEW_REQUIRED")
        reviewed = result["messages"][0]
        rejected = {
            item.tool_call_id
            for item in result["messages"][1:]
            if isinstance(item, ToolMessage)
        }
        approved = {call["id"] for call in reviewed.tool_calls} - rejected
        restored = message.model_copy(deep=True)
        restored.tool_calls = [originals[call["id"]] for call in reviewed.tool_calls]
        permits = [dict(item) for item in state.get("execution_permits") or []]
        evaluations = [dict(item) for item in state.get("permission_evaluations") or []]
        for item in pending:
            identity = ActionIdentity.from_storage(item["identity"])
            allowed = identity.tool_call_id in approved
            for evaluation in evaluations:
                if evaluation.get("identity") == item["identity"]:
                    evaluation["userDecision"] = "approve" if allowed else "reject"
                    evaluation["route"] = "allow" if allowed else "deny"
                    if not allowed:
                        evaluation["reasonCode"] = "PERMISSION_ACTION_DENIED"
            if allowed:
                permits.append(
                    self._permit_value(
                        ExecutionPermit.issue(permit_id=uuid4(), identity=identity)
                    )
                )
        return {
            "messages": [restored, *result["messages"][1:]],
            "pending_permission_actions": [],
            "execution_permits": permits,
            "permission_evaluations": evaluations,
        }

    def _is_user_denied(
        self, state: Mapping[str, object], identity: ActionIdentity
    ) -> bool:
        return any(
            isinstance(value, dict)
            and value.get("userDecision") == "reject"
            and value.get("identity") == identity.storage_value()
            for value in state.get("permission_evaluations") or []
        )

    def _permit_for(
        self, state: Mapping[str, object], identity: ActionIdentity
    ) -> ExecutionPermit | None:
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
        registry = await self.registry_service.refresh_registry_for_runtime(
            request.runtime
        )
        try:
            self._web_preflight(tool_call, effective, request.state)
            registry = self._scope_registry(registry, effective)
            action = self.normalizer.normalize(
                tool_call,
                mcp_registry=registry,
                network_mode=effective.sandbox_network_mode,
            )
            self._web_credentials(action)
            identity = self._identity(effective, tool_call, action)
        except ActionNormalizationError as error:
            category = error.category if error.category in {
                "WEB_ACCESS_DISABLED", "not_configured", "invalid_parameters", "url_not_allowed",
            } else "PERMISSION_REVIEW_REQUIRED"
            return _safe_tool_error(tool_call, category)
        except (ValueError, PluginRuntimeError):
            return _safe_tool_error(tool_call, "PERMISSION_REVIEW_REQUIRED")
        if self._is_user_denied(request.state, identity):
            return _safe_tool_error(tool_call, "PERMISSION_ACTION_DENIED")
        policy = self.policy.evaluate(
            profile=effective.permission_profile,
            action=action,
            effective=effective,
            matching_grant=self._matching_grant(
                state=request.state, action=action, effective=effective
            ),
        )
        if policy.route == "deny":
            return _safe_tool_error(tool_call, policy.reason_code)
        permit = self._permit_for(request.state, identity)
        if permit is None:
            return _safe_tool_error(tool_call, "PERMISSION_REVIEW_REQUIRED")

        async def invoke_admitted_tool():
            try:
                if action.kind == "web_read":
                    with bind_web_dispatch(action, identity, enabled=effective.web_access_enabled):
                        # ToolNode consumes the explicit per-call override. This
                        # capability stays in the trusted middleware request chain.
                        tool = getattr(request, "tool", None)
                        override = getattr(request, "override", None)
                        if tool is not None and callable(override):
                            return await handler(override(tool=handoff_web_dispatch_tool(tool)))
                        return await handler(request)
                return await handler(request)
            except PluginAdmissionError as error:
                # Only the local wrapper can issue this before MCP dispatch.
                # Peer errors and failures after admission retain unknown semantics.
                return _safe_tool_error(tool_call, error.category)

        try:
            return await ExecutionGate(
                ExecutionAttemptRepository(request.runtime.store)
            ).dispatch(
                action=action,
                identity=identity,
                permit=permit,
                handler=invoke_admitted_tool,
            )
        except ExecutionGateError as error:
            return _safe_tool_error(tool_call, error.category)
        except WebToolError as error:
            category = error.category
            if error.outcome == "unknown":
                category += "; EXECUTION_RESULT_UNKNOWN"
            return _safe_tool_error(tool_call, category)
