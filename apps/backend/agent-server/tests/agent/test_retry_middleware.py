from __future__ import annotations

import httpx
import openai

from app.agent.params.middleware.retry import (
    _is_retryable_model_exception,
    _is_retryable_tool_exception,
)


def api_status_error(status_code: int) -> openai.APIStatusError:
    request = httpx.Request("POST", "https://api.example.test/v1/chat/completions")
    response = httpx.Response(status_code, request=request)
    return openai.APIStatusError(
        f"status {status_code}",
        response=response,
        body=None,
    )


def test_model_retry_accepts_transient_network_errors() -> None:
    assert _is_retryable_model_exception(
        httpx.RemoteProtocolError("incomplete chunked read")
    )
    assert _is_retryable_model_exception(httpx.TimeoutException("timeout"))
    assert _is_retryable_model_exception(httpx.NetworkError("network"))
    assert _is_retryable_model_exception(
        openai.APIConnectionError(
            request=httpx.Request("GET", "https://api.example.test")
        )
    )
    assert _is_retryable_model_exception(
        openai.APITimeoutError(
            request=httpx.Request("GET", "https://api.example.test")
        )
    )


def test_model_retry_accepts_transient_openai_status_codes() -> None:
    for status_code in (408, 409, 429, 500, 502, 503):
        assert _is_retryable_model_exception(api_status_error(status_code))


def test_model_retry_rejects_non_transient_errors() -> None:
    for status_code in (400, 401, 403, 404, 422):
        assert not _is_retryable_model_exception(api_status_error(status_code))
    assert not _is_retryable_model_exception(ValueError("bad runtime model"))


def test_tool_retry_is_limited_to_transient_network_errors() -> None:
    assert _is_retryable_tool_exception(
        httpx.RemoteProtocolError("incomplete chunked read")
    )
    assert _is_retryable_tool_exception(httpx.TimeoutException("timeout"))
    assert _is_retryable_tool_exception(httpx.NetworkError("network"))
    assert not _is_retryable_tool_exception(ValueError("tool rejected"))
