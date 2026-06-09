from __future__ import annotations

import asyncio
from types import SimpleNamespace

from langchain_core.messages import AIMessage

from app.agent.runtime.modeling import ainvoke_with_retry
from app.agent.runtime.recovery import (
    is_output_token_limit_response,
    is_overloaded_error,
    is_rate_limit_error,
    is_retryable_model_error,
    retry_after_seconds,
    retry_delay_seconds,
)


class _RunnableWithFailures:
    def __init__(self, failures: list[Exception]) -> None:
        self.failures = failures
        self.calls = 0

    async def ainvoke(self, messages):
        self.calls += 1
        if self.failures:
            raise self.failures.pop(0)
        return AIMessage(content="ok")


def _settings() -> SimpleNamespace:
    return SimpleNamespace(
        model_retry_policy={
            "max_retries": 3,
            "initial_delay": 1.0,
            "backoff_factor": 2.0,
            "max_delay": 10.0,
            "jitter": False,
        }
    )


def test_classifies_retryable_model_errors_without_retrying_context_length() -> None:
    assert is_rate_limit_error(RuntimeError("429 rate limit exceeded"))
    assert is_overloaded_error(RuntimeError("529 overloaded"))
    assert is_retryable_model_error(TimeoutError("timed out"))
    assert is_retryable_model_error(ConnectionError("connection reset"))
    assert is_retryable_model_error(RuntimeError("HTTP 500 upstream unavailable"))

    assert not is_retryable_model_error(RuntimeError("context_length_exceeded"))
    assert not is_retryable_model_error(ValueError("bad local input"))


def test_retry_after_seconds_reads_provider_headers_case_insensitively() -> None:
    exc = RuntimeError("429")
    exc.response = SimpleNamespace(headers={"Retry-After": "2.5"})  # type: ignore[attr-defined]

    assert retry_after_seconds(exc) == 2.5

    direct = RuntimeError("529")
    direct.headers = {"retry-after": "3"}  # type: ignore[attr-defined]

    assert retry_after_seconds(direct) == 3.0


def test_retry_delay_uses_retry_after_before_exponential_jitter() -> None:
    assert retry_delay_seconds(
        attempt=2,
        initial_delay=0.5,
        backoff_factor=2.0,
        max_delay=10.0,
        retry_after=7.0,
        random_fn=lambda start, stop: 999,
    ) == 7.0

    assert retry_delay_seconds(
        attempt=2,
        initial_delay=0.5,
        backoff_factor=2.0,
        max_delay=10.0,
        random_fn=lambda start, stop: 0.25,
    ) == 2.25


def test_detects_output_token_limit_from_provider_metadata() -> None:
    assert is_output_token_limit_response(
        AIMessage(content="cut", response_metadata={"finish_reason": "length"})
    )
    assert is_output_token_limit_response(
        AIMessage(content="cut", response_metadata={"stop_reason": "max_tokens"})
    )
    assert is_output_token_limit_response(
        AIMessage(content="cut", response_metadata={"finish_reason": "MAX_TOKENS"})
    )

    assert not is_output_token_limit_response(
        AIMessage(content="done", response_metadata={"finish_reason": "stop"})
    )


def test_ainvoke_with_retry_uses_retry_after_for_transient_errors(monkeypatch) -> None:
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    exc = RuntimeError("429")
    exc.response = SimpleNamespace(headers={"Retry-After": "2.5"})  # type: ignore[attr-defined]
    runnable = _RunnableWithFailures([exc])
    monkeypatch.setattr("app.agent.runtime.modeling.asyncio.sleep", fake_sleep)

    result = asyncio.run(ainvoke_with_retry(runnable, [], _settings()))

    assert result.content == "ok"
    assert runnable.calls == 2
    assert sleeps == [2.5]


def test_ainvoke_with_retry_does_not_retry_context_length_errors() -> None:
    runnable = _RunnableWithFailures([RuntimeError("context_length_exceeded")])

    try:
        asyncio.run(ainvoke_with_retry(runnable, [], _settings()))
    except RuntimeError as exc:
        assert "context_length_exceeded" in str(exc)
    else:
        raise AssertionError("Expected context length error to bubble")

    assert runnable.calls == 1
