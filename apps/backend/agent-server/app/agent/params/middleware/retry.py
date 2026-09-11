from __future__ import annotations

import httpx
import openai
from langchain.agents.middleware import ModelRetryMiddleware, ToolRetryMiddleware


def _is_retryable_openai_status(error: openai.APIStatusError) -> bool:
    status_code = error.status_code
    return status_code in {408, 409, 429} or status_code >= 500


def _is_retryable_model_exception(error: Exception) -> bool:
    if isinstance(
        error,
        (
            httpx.RemoteProtocolError,
            httpx.TimeoutException,
            httpx.NetworkError,
            openai.APIConnectionError,
            openai.APITimeoutError,
        ),
    ):
        return True
    if isinstance(error, openai.APIStatusError):
        return _is_retryable_openai_status(error)
    return False


def _is_retryable_tool_exception(error: Exception) -> bool:
    return isinstance(
        error,
        (
            httpx.RemoteProtocolError,
            httpx.TimeoutException,
            httpx.NetworkError,
        ),
    )


def create_tool_retry_middleware() -> ToolRetryMiddleware:
    return ToolRetryMiddleware(
        max_retries=1,
        tools=["ls", "read_file", "glob", "grep"],
        retry_on=_is_retryable_tool_exception,
        on_failure="continue",
        initial_delay=0.5,
        backoff_factor=2.0,
        max_delay=4.0,
        jitter=True,
    )


def create_model_retry_middleware() -> ModelRetryMiddleware:
    return ModelRetryMiddleware(
        max_retries=2,
        retry_on=_is_retryable_model_exception,
        on_failure="continue",
        initial_delay=1.0,
        backoff_factor=2.0,
        max_delay=10.0,
        jitter=True,
    )
