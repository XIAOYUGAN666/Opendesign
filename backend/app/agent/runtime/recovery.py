from __future__ import annotations

import random
import re
from collections.abc import Callable, Mapping
from email.utils import parsedate_to_datetime
from time import time
from typing import Any

from langchain_core.messages import AIMessage

ESCALATED_MAX_TOKENS = 64_000
MAX_OUTPUT_TOKEN_RECOVERY_ATTEMPTS = 3
CONTINUATION_PROMPT = (
    "Output token limit hit. Resume directly - no apology, no recap of what "
    "you were doing. Pick up mid-thought if that is where the cut happened. "
    "Break remaining work into smaller pieces."
)

_OUTPUT_TOKEN_LIMIT_REASONS = {
    "length",
    "max_tokens",
    "max_output_tokens",
    "output_token_limit",
}
_CONTEXT_LENGTH_MARKERS = (
    "prompt_too_long",
    "prompt is too long",
    "too many tokens",
    "context length",
    "context_length_exceeded",
    "max_context_window",
)
_TIMEOUT_MARKERS = ("timeout", "timed out")
_CONNECTION_MARKERS = ("connection reset", "connection error", "connecterror")
_HTTP_STATUS_PATTERN = re.compile(r"\b(?:http\s*)?(?P<status>[45]\d{2})\b")


def _exception_text(exc: BaseException) -> str:
    parts = [
        type(exc).__name__,
        str(exc),
        str(getattr(exc, "lc_error_code", "") or ""),
    ]
    return " ".join(parts).lower()


def _status_code(exc: BaseException) -> int | None:
    for value in (
        getattr(exc, "status_code", None),
        getattr(getattr(exc, "response", None), "status_code", None),
    ):
        try:
            if value is not None:
                return int(value)
        except (TypeError, ValueError):
            continue
    match = _HTTP_STATUS_PATTERN.search(_exception_text(exc))
    if match:
        return int(match.group("status"))
    return None


def is_context_length_exception(exc: BaseException) -> bool:
    text = _exception_text(exc)
    return any(marker in text for marker in _CONTEXT_LENGTH_MARKERS)


def is_rate_limit_error(exc: BaseException) -> bool:
    if _status_code(exc) == 429:
        return True
    text = _exception_text(exc)
    return "429" in text or "rate limit" in text or "ratelimit" in text


def is_overloaded_error(exc: BaseException) -> bool:
    if _status_code(exc) == 529:
        return True
    text = _exception_text(exc)
    return "529" in text or "overloaded" in text


def is_retryable_model_error(exc: BaseException) -> bool:
    if is_context_length_exception(exc):
        return False
    if isinstance(exc, ValueError | TypeError | ArithmeticError | LookupError):
        return False
    if is_rate_limit_error(exc) or is_overloaded_error(exc):
        return True
    if isinstance(exc, TimeoutError | ConnectionError):
        return True

    status_code = _status_code(exc)
    if status_code is not None:
        return 500 <= status_code < 600

    text = _exception_text(exc)
    if any(marker in text for marker in _TIMEOUT_MARKERS):
        return True
    return any(marker in text for marker in _CONNECTION_MARKERS)


def _headers_from_exception(exc: BaseException) -> Mapping[str, Any]:
    headers = getattr(exc, "headers", None)
    if isinstance(headers, Mapping):
        return headers

    response_headers = getattr(getattr(exc, "response", None), "headers", None)
    if isinstance(response_headers, Mapping):
        return response_headers
    return {}


def retry_after_seconds(exc: BaseException) -> float | None:
    headers = _headers_from_exception(exc)
    value: Any = None
    for key, header_value in headers.items():
        if str(key).lower() == "retry-after":
            value = header_value
            break
    if value is None:
        return None

    raw = str(value).strip()
    if not raw:
        return None
    try:
        return max(0.0, float(raw))
    except ValueError:
        try:
            parsed = parsedate_to_datetime(raw)
        except (TypeError, ValueError):
            return None
        return max(0.0, parsed.timestamp() - time())


def retry_delay_seconds(
    *,
    attempt: int,
    initial_delay: float,
    backoff_factor: float,
    max_delay: float,
    retry_after: float | None = None,
    jitter: bool = True,
    random_fn: Callable[[float, float], float] = random.uniform,
) -> float:
    if retry_after is not None:
        return max(0.0, retry_after)

    base = max(0.0, initial_delay)
    if backoff_factor > 0:
        base *= backoff_factor ** max(0, attempt)
    base = min(base, max(0.0, max_delay))
    if not jitter or base <= 0:
        return base
    return base + random_fn(0.0, base * 0.25)


def is_output_token_limit_response(message: Any) -> bool:
    metadata = getattr(message, "response_metadata", None) or {}
    if not isinstance(metadata, Mapping):
        return False

    candidates = (
        metadata.get("finish_reason"),
        metadata.get("stop_reason"),
        metadata.get("finishReason"),
        metadata.get("stopReason"),
    )
    return any(
        str(reason or "").strip().lower() in _OUTPUT_TOKEN_LIMIT_REASONS
        for reason in candidates
    )


def merge_output_token_responses(
    partial_responses: list[AIMessage],
    final_response: AIMessage,
) -> AIMessage:
    if not partial_responses:
        return final_response

    parts: list[Any] = []
    for response in [*partial_responses, final_response]:
        content = response.content
        if isinstance(content, str):
            if content:
                parts.append(content)
        elif isinstance(content, list):
            parts.extend(content)
        elif content is not None:
            parts.append(str(content))

    if all(isinstance(part, str) for part in parts):
        content: Any = "\n\n".join(parts)
    else:
        content = parts
    return final_response.model_copy(update={"content": content})
