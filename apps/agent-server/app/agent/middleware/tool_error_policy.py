from __future__ import annotations

import json
from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain.agents.middleware.types import ToolCallRequest
from langchain_core.messages import ToolMessage
from pydantic import ValidationError

from app.agent.policy.models import FailurePolicy
from app.agent.tools.executor import ToolExecutionRejected
from app.settings import MissingSettingsError


def classify_tool_error(error: BaseException) -> str:
    if isinstance(error, ToolExecutionRejected):
        return error.error_class
    if isinstance(error, ValidationError):
        return "validation_error"
    if isinstance(error, MissingSettingsError):
        return "missing_settings"
    text = str(error).lower()
    if "ssl" in text or "connection" in text or "network" in text:
        return "network_error"
    if "missing" in text or "settings" in text:
        return "missing_settings"
    if "validation" in text:
        return "validation_error"
    return "unexpected_error"


class ToolErrorPolicyMiddleware(AgentMiddleware):
    tools = ()

    def __init__(self, failure_policy: FailurePolicy | None = None) -> None:
        self.failure_policy = failure_policy or FailurePolicy()

    def wrap_tool_call(self, request: ToolCallRequest, handler: Any) -> Any:
        try:
            return handler(request)
        except BaseException as error:
            policy = self._failure_policy(request.state)
            error_class = classify_tool_error(error)
            if error_class == "network_error" and policy.networkError == "retry_once":
                try:
                    return handler(request)
                except BaseException as retry_error:
                    error = retry_error
                    error_class = classify_tool_error(retry_error)
            return self._error_message(request, error, error_class, policy)

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Any) -> Any:
        try:
            return await handler(request)
        except BaseException as error:
            policy = self._failure_policy(request.state)
            error_class = classify_tool_error(error)
            if error_class == "network_error" and policy.networkError == "retry_once":
                try:
                    return await handler(request)
                except BaseException as retry_error:
                    error = retry_error
                    error_class = classify_tool_error(retry_error)
            return self._error_message(request, error, error_class, policy)

    def _failure_policy(self, state: dict) -> FailurePolicy:
        policy = state.get("policy")
        if policy is not None and getattr(policy, "failurePolicy", None) is not None:
            return policy.failurePolicy
        return self.failure_policy

    def _error_message(
        self,
        request: ToolCallRequest,
        error: BaseException,
        error_class: str,
        policy: FailurePolicy,
    ) -> ToolMessage:
        if error_class == "unexpected_error" and policy.unexpectedError == "raise":
            raise error
        return ToolMessage(
            content=json.dumps(
                {
                    "errorClass": error_class,
                    "message": str(error),
                },
                ensure_ascii=False,
            ),
            tool_call_id=request.tool_call["id"],
            name=request.tool_call["name"],
            status="error",
        )
