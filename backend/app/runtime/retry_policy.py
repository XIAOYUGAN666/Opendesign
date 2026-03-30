from __future__ import annotations

from dataclasses import dataclass


def is_retryable(*, status: str, retry_count: int, max_retries: int) -> tuple[bool, str]:
    if status not in {"failed", "failed_retryable"}:
        return False, "任务当前状态不可重试"
    if retry_count >= max_retries:
        return False, "已达到最大重试次数"
    return True, "ok"


@dataclass(slots=True)
class RetryDecision:
    code: str
    message: str
    retryable: bool


def classify_retry_error(exc: Exception) -> RetryDecision:
    message = str(exc) or exc.__class__.__name__
    lowered = message.lower()
    if isinstance(exc, TimeoutError) or "timeout" in lowered:
        return RetryDecision(
            code="RETRYABLE_TIMEOUT",
            message="工具调用超时，可重试",
            retryable=True,
        )
    if "tempor" in lowered or "unavailable" in lowered:
        return RetryDecision(
            code="RETRYABLE_DEPENDENCY",
            message="外部依赖暂不可用，可重试",
            retryable=True,
        )
    if "permission" in lowered or "forbidden" in lowered:
        return RetryDecision(
            code="NON_RETRYABLE_PERMISSION",
            message="权限不足，无法重试",
            retryable=False,
        )
    return RetryDecision(
        code="NON_RETRYABLE_INTERNAL",
        message="不可恢复错误",
        retryable=False,
    )
