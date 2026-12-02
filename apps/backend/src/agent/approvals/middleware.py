from __future__ import annotations

import logging
import re
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any, Protocol, runtime_checkable
from uuid import uuid4

from langchain.agents.middleware import (
    AgentMiddleware,
    HumanInTheLoopMiddleware,
    ModelRequest,
    ModelResponse,
)
from langchain.agents.middleware.types import ExtendedModelResponse
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.types import Command

from src.agent.approvals.gate import (
    ExecutionAttemptRepository,
    ExecutionGate,
    ExecutionGateError,
    ExecutionPermit,
    attempt_key,
)
from src.agent.approvals.grants import (
    GrantDescriptor,
    ThreadApprovalGrant,
    matches_thread_grant,
)
from src.agent.approvals.interrupts import (
    ApprovalActionRequest,
    build_approval_action,
)
from src.agent.approvals.normalizer import ActionNormalizer
from src.agent.approvals.policy import PermissionPolicy
from src.agent.approvals.presentation import safe_display_for
from src.agent.approvals.reviewer import (
    ReviewCallInput,
    ReviewOutcome,
    review_calls,
)
from src.agent.approvals.state import ApprovalMiddlewareState
from src.agent.approvals.tool_input import materialize_tool_input
from src.agent.approvals.types import (
    ActionIdentity,
    ActionNormalizationError,
    NormalizedAction,
    canonical_hash,
)
from src.agent.approvals.web_dispatch import bind_web_dispatch, handoff_web_dispatch_tool
from src.agent.execution.approval import request_network_decision
from src.agent.execution.backend import (
    NativeDispatch,
    NativeWorkspaceScope,
    bind_native_dispatch,
    native_action_for,
)
from src.agent.execution.runner_client import LocalExecutionError
from src.agent.models.environment import ModelEnvironment
from src.agent.plugins.catalog import PluginToolCatalog
from src.agent.plugins.discovery_contract import PLUGIN_DISCOVERY_TOOL_NAME
from src.agent.plugins.errors import McpToolOutcomeUnknown, PluginAdmissionError, PluginRuntimeError
from src.agent.runtime.run_context import EffectiveRunContext
from src.agent.subagents.collaboration.tasks import (
    COLLABORATION_TOOL_NAMES,
    KNOWLEDGE_TASK_TOOL_NAMES,
    SampleKey,
    TaskRepository,
    TurnKey,
)
from src.agent.tools.client import WebToolError
from src.agent.tools.environment import ToolEnvironment, load_tool_environment
from src.agent.tools.errors import safe_tool_error_text, tool_error_artifact, tool_error_message
from src.agent.tools.user_input_contract import USER_INPUT_TOOLS

_MCP_PREPARATION_ERRORS = frozenset(
    {
        "toolBindingUnavailable",
        "mcpConnectionFailed",
        "mcpStartupTimeout",
        "mcpAuthorizationRequired",
        "installationUnavailable",
        "toolBlocked",
        "capabilityDrift",
        "toolIdentityMismatch",
        "scopeUnavailable",
        "ACTION_ARGUMENTS_INVALID",
    }
)
_SAFE_MCP_ID = re.compile(r"[A-Za-z0-9_.@-]{1,160}")
_MAX_REPORTED_MCP_FAILURES = 10
_MCP_PREPARATION_DENIED_ARGS_SHA256 = "mcpPreparationDeniedArgsSha256"


@runtime_checkable
class _DynamicPluginRegistry(Protocol):
    @property
    def discovery_tool(self) -> BaseTool | None: ...

    async def model_catalog(self) -> PluginToolCatalog: ...

    async def prepare_call(
        self, tool_call: Mapping[str, Any], advertised_catalog: PluginToolCatalog
    ) -> PluginToolCatalog: ...

    def validate_prepared(self, tool_call: Mapping[str, Any]) -> PluginToolCatalog: ...


def _tool_name(tool: BaseTool | dict[str, Any]) -> str | None:
    return tool.get("name") if isinstance(tool, dict) else tool.name


def _safe_preparation_error(error: PluginAdmissionError) -> str:
    if error.category in _MCP_PREPARATION_ERRORS:
        return error.category
    return "toolBindingUnavailable"


def _mcp_arguments_hash(tool_call: Mapping[str, object]) -> str | None:
    arguments = tool_call.get("args")
    if not isinstance(arguments, dict):
        return None
    try:
        return canonical_hash({"args": arguments})
    except (TypeError, ValueError):
        return None


def recorded_mcp_preparation_failure(
    tool_call: Mapping[str, object], evaluations: object
) -> str | None:
    """Read exact, pre-permit denial evidence from the current model batch."""
    if not isinstance(evaluations, (list, tuple)):
        return None
    matches = [
        item for item in evaluations
        if isinstance(item, dict) and item.get("toolCallId") == tool_call.get("id")
    ]
    if len(matches) != 1:
        return None
    evaluation = matches[0]
    reason = evaluation.get("reasonCode")
    fingerprint = _mcp_arguments_hash(tool_call)
    if (
        evaluation.get("toolName") == tool_call.get("name")
        and evaluation.get("route") == "deny"
        and "action" in evaluation and evaluation["action"] is None
        and "identity" in evaluation and evaluation["identity"] is None
        and isinstance(reason, str) and reason in _MCP_PREPARATION_ERRORS
        and fingerprint is not None
        and evaluation.get(_MCP_PREPARATION_DENIED_ARGS_SHA256) == fingerprint
    ):
        return reason
    return None


def _with_plugin_readiness(
    request: ModelRequest, catalog: PluginToolCatalog
) -> ModelRequest:
    failures = [
        f"- {plugin_id} / {server_id}: {reason}"
        for plugin_id, server_id, reason in catalog.server_failures
        if reason in _MCP_PREPARATION_ERRORS
        and _SAFE_MCP_ID.fullmatch(plugin_id)
        and _SAFE_MCP_ID.fullmatch(server_id)
    ][:_MAX_REPORTED_MCP_FAILURES]
    if not failures:
        return request
    message = request.system_message or SystemMessage(content=[])
    note = (
        "MCP connector status for this model step. Explain a listed failure when it affects the task.\n"
        + "\n".join(failures)
    )
    return request.override(
        system_message=message.model_copy(
            update={"content": [*message.content_blocks, {"type": "text", "text": note}]}
        )
    )


def _last_ai_message(messages: Sequence[object]) -> AIMessage | None:
    return next(
        (item for item in reversed(messages) if isinstance(item, AIMessage)), None
    )


def _latest_user_intent(messages: Sequence[object]) -> str:
    for item in reversed(messages):
        if isinstance(item, HumanMessage) and isinstance(item.content, str):
            mail = item.additional_kwargs.get("collaboration_mail")
            if item.additional_kwargs.get("collaboration_history") or isinstance(mail, dict) and mail.get("kind") != "steer":
                continue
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
        collaboration: TaskRepository | None = None,
    ) -> None:
        self.collaboration = collaboration
        self.registry_service = registry_service or _EmptyRegistryService()
        self.dynamic_registry = (
            self.registry_service
            if isinstance(self.registry_service, _DynamicPluginRegistry)
            else None
        )
        self.reviewer = reviewer
        self.workspace_scope = workspace_scope
        self.tool_environment = tool_environment or load_tool_environment()
        if self.reviewer is None and model_environment is not None:
            from src.agent.approvals.reviewer import create_reviewer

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
        value = getattr(self.workspace_scope, "effective_run_context", None)
        if value is None:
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

    async def _prepare_native(self, tool_call, identity, state, effective):
        from src.agent.execution.contracts_generated import RequestedScope4
        from src.agent.tools.request_permissions import (
            EXECUTE_OUTSIDE_SANDBOX,
            matching_native_scopes,
        )

        if not isinstance(self.workspace_scope, NativeWorkspaceScope):
            return None
        action = native_action_for(tool_call)
        if action is None:
            return None
        inputs = await self.workspace_scope.command_inputs(action)
        return action, await self.workspace_scope.native.prepare(
            attempt_key(identity), action, authorized=matching_native_scopes(state, effective),
            requested=[RequestedScope4(kind="outsideSandbox")] if tool_call["name"] == EXECUTE_OUTSIDE_SANDBOX else (),
            input_directory=inputs,
            timeout_seconds=tool_call.get("args", {}).get("timeout"),
        )

    async def _review_native_network(self, effective, identity, state, event) -> bool:
        if event.requires_human or effective.permission_profile == "ask_user":
            return request_network_decision(identity, event)
        if effective.permission_profile != "auto_review" or self.reviewer is None:
            return False
        request = ReviewCallInput(
            user_intent=_latest_user_intent(state.get("messages") or []),
            workspace_display_name=str(effective.workspace_id),
            normalized_action={"kind": "network", "destination": {"host": event.host, "port": event.port, "protocol": event.protocol}},
            action_identity=identity,
        )
        (outcome,) = await review_calls([request], reviewer=self.reviewer)
        return outcome.status == "approved"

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
        from src.agent.plugins.run_scope import resolve_logical_scope
        if effective is None or effective.plugin_scope_ref is None:
            raise PluginRuntimeError("scopeUnavailable")
        scope = resolve_logical_scope(effective.plugin_scope_ref, effective.thread_id)
        if scope.logical_run_id != effective.logical_run_id:
            raise PluginRuntimeError("scopeUnavailable")
        return scope.catalog

    def _require_dynamic_scope(self, effective: EffectiveRunContext | None) -> None:
        from src.agent.plugins.run_scope import resolve_logical_scope

        if (
            self.dynamic_registry is None
            or effective is None
            or effective.plugin_scope_ref is None
        ):
            raise PluginAdmissionError("scopeUnavailable")
        try:
            scope = resolve_logical_scope(effective.plugin_scope_ref, effective.thread_id)
        except PluginRuntimeError:
            raise PluginAdmissionError("scopeUnavailable") from None
        if (
            scope.logical_run_id != effective.logical_run_id
            or scope.catalog is not self.dynamic_registry
        ):
            raise PluginAdmissionError("scopeUnavailable")

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse | ExtendedModelResponse:
        effective = self._effective(request.state)
        dynamic_registry = self.dynamic_registry
        advertised = PluginToolCatalog()
        discovery = None
        if dynamic_registry is not None:
            tools = [
                tool for tool in request.tools
                if _tool_name(tool) != PLUGIN_DISCOVERY_TOOL_NAME
            ]
            try:
                self._require_dynamic_scope(effective)
                advertised = await dynamic_registry.model_catalog()
                self._require_dynamic_scope(effective)
                discovery = dynamic_registry.discovery_tool
            except PluginRuntimeError:
                advertised = PluginToolCatalog()
                self.logger.warning(
                    "permission evaluation denied stage=scope category=scopeUnavailable"
                )
            if discovery is not None:
                tools.append(discovery)
            tools.extend(advertised.tools)
            request = _with_plugin_readiness(request.override(tools=tools), advertised)
        response = await handler(request)
        ai_message = _last_ai_message(response.result)
        if ai_message is None or not ai_message.tool_calls:
            return response
        registry = PluginToolCatalog()
        if dynamic_registry is None:
            try:
                registry = self._scope_registry(
                    await self.registry_service.get_registry_for_runtime(request.runtime), effective
                )
            except PluginRuntimeError as error:
                category = error.category if error.category in {
                    "scopeUnavailable", "capabilityDrift", "toolIdentityMismatch", "toolBlocked",
                } else "scopeUnavailable"
                self.logger.warning("permission evaluation denied stage=scope category=%s", category)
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
                if tool_call.get("name") == PLUGIN_DISCOVERY_TOOL_NAME:
                    if discovery is None:
                        raise ActionNormalizationError("ACTION_UNREGISTERED")
                    self._require_dynamic_scope(effective)
                call_registry = registry
                if (
                    dynamic_registry is not None
                    and tool_call.get("name") in advertised.tools_by_adapter_name
                ):
                    self._require_dynamic_scope(effective)
                    materialize_tool_input(tool_call, ai_message, [*request.messages, *response.result])
                    call_registry = await dynamic_registry.prepare_call(tool_call, advertised)
                    self._require_dynamic_scope(effective)
                elif tool_call.get("name") in registry.tools_by_adapter_name:
                    materialize_tool_input(tool_call, ai_message, [*request.messages, *response.result])
                action = self.normalizer.normalize(
                    tool_call,
                    mcp_registry=call_registry,
                )
                self._web_credentials(action)
                identity = self._identity(effective, tool_call, action)
                native = await self._prepare_native(tool_call, identity, request.state, effective)
            except LocalExecutionError:
                evaluations.append(self._evaluation(tool_call=tool_call, action=None, identity=None,
                    route="deny", reason_code="LOCAL_EXECUTION_UNAVAILABLE"))
                continue
            except PluginAdmissionError as error:
                category = _safe_preparation_error(error)
                self.logger.warning(
                    "permission evaluation denied stage=plugin_preparation category=%s",
                    category,
                )
                denial = self._evaluation(
                    tool_call=tool_call,
                    action=None,
                    identity=None,
                    route="deny",
                    reason_code=category,
                )
                fingerprint = _mcp_arguments_hash(tool_call)
                if fingerprint is not None:
                    denial[_MCP_PREPARATION_DENIED_ARGS_SHA256] = fingerprint
                evaluations.append(denial)
                continue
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
                native_preparation=native[1] if native is not None else None,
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
                if action.kind in {"web_read", "permissions", "file_read", "file_write", "execute"}:
                    display = safe_display_for(tool_call=tool_call, action=action)
                    if display is None:
                        evaluation["route"] = "deny"
                        evaluation["reasonCode"] = "APPROVAL_DISPLAY_UNAVAILABLE"
                        continue
                    review_action = {
                        "kind": action.kind, "toolName": action.tool_name,
                        "normalizedActionHash": action.normalized_action_hash,
                        "display": display.model_dump(mode="json"),
                    }
                    if action.kind == "web_read":
                        review_action.update(provider="deepseek", operation=action.normalized_payload["operation"])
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
        substitution = False
        if marker := state.get("collaboration_approval_resume"):
            effective = self._effective(state)
            generation = message.response_metadata.get("collaboration_sample")
            if self.collaboration is None or effective is None or type(generation) is not int:
                raise ValueError("APPROVAL_INTERRUPT_STALE")
            pause = await self.collaboration.approval_for_sample(
                SampleKey(TurnKey(effective.thread_id, effective.logical_run_id), generation),
            )
            if pause is None or pause.state != "superseded" or marker != str(pause.resume_id):
                raise ValueError("APPROVAL_INTERRUPT_STALE")
            substitution = True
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
        if substitution and approved.intersection(pause.tool_ids):
            raise ValueError("APPROVAL_INTERRUPT_STALE")
        if substitution:
            for item in result["messages"][1:]:
                if isinstance(item, ToolMessage) and item.tool_call_id in pause.tool_ids:
                    item.response_metadata["collaboration_superseded"] = True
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
                        evaluation["reasonCode"] = "TOOL_SUPERSEDED" if substitution else "PERMISSION_ACTION_DENIED"
                        if substitution:
                            evaluation.pop("userDecision", None)
            if allowed:
                permits.append(
                    self._permit_value(
                        ExecutionPermit.issue(permit_id=uuid4(), identity=identity)
                    )
                )
        return {
            "messages": [restored, *result["messages"][1:]],
            "pending_permission_actions": [],
            **({"collaboration_approval_resume": None} if substitution else {}),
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
        if tool_call.get("name") in KNOWLEDGE_TASK_TOOL_NAMES | COLLABORATION_TOOL_NAMES | USER_INPUT_TOOLS and request.tool is None:
            return _safe_tool_error(tool_call, "ACTION_UNREGISTERED")
        effective = self._effective(request.state)
        if effective is None:
            return _safe_tool_error(tool_call, "PERMISSION_REVIEW_REQUIRED")
        dynamic_registry = self.dynamic_registry
        dynamic_tool = None
        try:
            self._web_preflight(tool_call, effective, request.state)
            if dynamic_registry is None:
                registry = self._scope_registry(
                    await self.registry_service.refresh_registry_for_runtime(request.runtime), effective
                )
                action = self.normalizer.normalize(
                    tool_call,
                    mcp_registry=registry,
                )
            else:
                try:
                    action = self.normalizer.normalize(
                        tool_call
                    )
                except ActionNormalizationError as error:
                    if error.category != "ACTION_UNREGISTERED":
                        raise
                    self._require_dynamic_scope(effective)
                    reason = recorded_mcp_preparation_failure(
                        tool_call, request.state.get("permission_evaluations")
                    )
                    if reason is not None:
                        return _safe_tool_error(tool_call, reason)
                    registry = dynamic_registry.validate_prepared(tool_call)
                    action = self.normalizer.normalize(
                        tool_call,
                        mcp_registry=registry,
                    )
                    dynamic_tool = registry.tools_by_adapter_name[action.tool_name].tool
            if action.tool_name == PLUGIN_DISCOVERY_TOOL_NAME:
                self._require_dynamic_scope(effective)
            self._web_credentials(action)
            identity = self._identity(effective, tool_call, action)
            native = await self._prepare_native(tool_call, identity, request.state, effective)
        except LocalExecutionError:
            return _safe_tool_error(tool_call, "LOCAL_EXECUTION_UNAVAILABLE")
        except PluginAdmissionError as error:
            return _safe_tool_error(tool_call, _safe_preparation_error(error))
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
            native_preparation=native[1] if native is not None else None,
        )
        if policy.route == "deny":
            return _safe_tool_error(tool_call, policy.reason_code)
        permit = self._permit_for(request.state, identity)
        if permit is None:
            return _safe_tool_error(tool_call, "PERMISSION_REVIEW_REQUIRED")

        sample = None
        if self.collaboration is not None and action.tool_name not in {"wait_agent", "wait_knowledge_task"}:
            messages = request.state.get("messages") or []
            proposal = next((
                message for message in reversed(messages)
                if isinstance(message, AIMessage)
                and any(call["id"] == identity.tool_call_id for call in message.tool_calls)
            ), None)
            generation = proposal.response_metadata.get("collaboration_sample") if proposal is not None else None
            if type(generation) is not int:
                return _safe_tool_error(tool_call, "TOOL_SUPERSEDED")
            sample = SampleKey(TurnKey(effective.thread_id, effective.logical_run_id), generation)

        async def invoke_admitted_tool():
            try:
                if native is not None:
                    from src.agent.execution.backend import absolute_file_result
                    from src.agent.tools.request_permissions import EXECUTE_OUTSIDE_SANDBOX

                    native_action, preparation = native

                    async def review(event) -> bool:
                        return await self._review_native_network(effective, identity, request.state, event)

                    with bind_native_dispatch(NativeDispatch(native_action, preparation, True, review)):
                        assert isinstance(self.workspace_scope, NativeWorkspaceScope)
                        if action.tool_name == EXECUTE_OUTSIDE_SANDBOX:
                            output = await self.workspace_scope.backend.aexecute(tool_call["args"]["command"])
                            return ToolMessage(
                                name=action.tool_name, tool_call_id=tool_call["id"], content=output.output,
                                status="success" if output.exit_code == 0 else "error",
                            )
                        absolute = await absolute_file_result(self.workspace_scope.backend, native_action, tool_call)
                        if absolute is not None:
                            return absolute
                        result = await handler(request)
                elif dynamic_tool is not None:
                    return await handler(request.override(tool=dynamic_tool))
                elif action.kind == "web_read":
                    with bind_web_dispatch(action, identity, enabled=effective.web_access_enabled):
                        # ToolNode consumes the explicit per-call override. This
                        # capability stays in the trusted middleware request chain.
                        tool = getattr(request, "tool", None)
                        override = getattr(request, "override", None)
                        if tool is not None and callable(override):
                            return await handler(override(tool=handoff_web_dispatch_tool(tool)))
                        return await handler(request)
                else:
                    result = await handler(request)
                if action.kind == "execute" and isinstance(result, ToolMessage) and isinstance(result.artifact, dict):
                    exit_code = result.artifact.get("exit_code")
                    if type(exit_code) is int and exit_code != 0:
                        output = result.content if isinstance(result.content, str) else ""
                        command = tool_call["args"].get("command")
                        output = safe_tool_error_text(output, secrets=(command,) if isinstance(command, str) else ())
                        diagnostic = tool_error_artifact("command", "failed", (f"exit_code: {exit_code}", output))
                        return tool_error_message(tool_call, f"commandExitCode:{exit_code}", diagnostic)
                return result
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
                collaboration=(self.collaboration, sample) if sample is not None else None,
                native=native is not None,
            )
        except LocalExecutionError as error:
            return _safe_tool_error(tool_call, str(error))
        except ExecutionGateError as error:
            if error.diagnostic is not None:
                return tool_error_message(tool_call, error.category, error.diagnostic)
            if isinstance(error.__cause__, McpToolOutcomeUnknown):
                return tool_error_message(tool_call, error.category, error.__cause__.diagnostic)
            return _safe_tool_error(tool_call, error.category)
        except WebToolError as error:
            category = error.category
            if error.outcome == "unknown":
                category += "; EXECUTION_RESULT_UNKNOWN"
                return tool_error_message(tool_call, category, tool_error_artifact("web", "unknown", error.details))
            return _safe_tool_error(tool_call, category)
