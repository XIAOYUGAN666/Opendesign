from langchain.agents.middleware.types import ToolCallRequest
from langchain_core.messages import ToolMessage
import pytest

from app.agent.middleware.tool_error_policy import (
    ToolErrorPolicyMiddleware,
    classify_tool_error,
)
from app.agent.policy.models import FailurePolicy
from app.agent.tools.executor import ToolExecutionRejected
from pydantic import ValidationError, BaseModel
from app.settings import MissingSettingsError


def test_classify_ssl_error_as_network_error() -> None:
    error = RuntimeError("SSL: UNEXPECTED_EOF_WHILE_READING")

    assert classify_tool_error(error) == "network_error"


def test_classify_provider_stopped_error() -> None:
    error = ToolExecutionRejected("provider_stopped", "Provider stopped")

    assert classify_tool_error(error) == "provider_stopped"


def test_classify_validation_error() -> None:
    class Payload(BaseModel):
        name: str

    try:
        Payload.model_validate({})
    except ValidationError as error:
        assert classify_tool_error(error) == "validation_error"
    else:
        raise AssertionError("validation error expected")


def test_classify_missing_settings_error() -> None:
    assert classify_tool_error(MissingSettingsError(("TAVILY_API_KEY",))) == "missing_settings"


def test_classify_unexpected_error() -> None:
    assert classify_tool_error(RuntimeError("boom")) == "unexpected_error"


def test_tool_error_policy_returns_structured_error_message() -> None:
    middleware = ToolErrorPolicyMiddleware()
    request = ToolCallRequest(
        tool_call={"id": "call_1", "name": "web_search", "args": {}},
        tool=None,
        state={},
        runtime=None,
    )

    result = middleware.wrap_tool_call(
        request,
        lambda next_request: (_ for _ in ()).throw(RuntimeError("SSL failure")),
    )

    assert isinstance(result, ToolMessage)
    assert result.status == "error"
    assert '"errorClass": "network_error"' in result.content


def test_tool_error_policy_retries_network_error_once() -> None:
    middleware = ToolErrorPolicyMiddleware(
        FailurePolicy(networkError="retry_once")
    )
    request = ToolCallRequest(
        tool_call={"id": "call_2", "name": "web_search", "args": {}},
        tool=None,
        state={},
        runtime=None,
    )
    attempts = 0

    def flaky_handler(next_request: ToolCallRequest) -> ToolMessage:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("network unavailable")
        return ToolMessage(
            content="ok",
            tool_call_id=next_request.tool_call["id"],
            name=next_request.tool_call["name"],
            status="success",
        )

    result = middleware.wrap_tool_call(request, flaky_handler)

    assert result.status == "success"
    assert attempts == 2


@pytest.mark.asyncio
async def test_tool_error_policy_handles_async_tool_errors() -> None:
    middleware = ToolErrorPolicyMiddleware()
    request = ToolCallRequest(
        tool_call={"id": "call_3", "name": "web_search", "args": {}},
        tool=None,
        state={},
        runtime=None,
    )

    async def failing_handler(next_request: ToolCallRequest) -> ToolMessage:
        raise RuntimeError("network unavailable")

    result = await middleware.awrap_tool_call(request, failing_handler)

    assert result.status == "error"
    assert '"errorClass": "network_error"' in result.content
