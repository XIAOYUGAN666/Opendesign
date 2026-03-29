from __future__ import annotations

import asyncio
from dataclasses import dataclass


@dataclass(slots=True)
class RuntimeErrorDecision:
    code: str
    message: str
    retry_hint: str
    retryable: bool


def classify_runtime_error(exc: Exception) -> RuntimeErrorDecision:
    message = str(exc) or exc.__class__.__name__
    lowered = message.lower()

    if isinstance(exc, TimeoutError | asyncio.TimeoutError) or "timeout" in lowered:
        return RuntimeErrorDecision(
            code="PROVIDER_TIMEOUT",
            message=message,
            retry_hint="模型调用超时，请检查网络或模型负载后重试。",
            retryable=True,
        )

    if "forbidden" in lowered or "unauthorized" in lowered:
        return RuntimeErrorDecision(
            code="FORBIDDEN_SCOPE",
            message=message,
            retry_hint="权限不足，请确认当前身份或管理员临时授权后重试。",
            retryable=False,
        )

    return RuntimeErrorDecision(
        code="INTERNAL_ERROR",
        message=message,
        retry_hint="发生运行时错误，可手动重试；若持续失败请查看错误日志。",
        retryable=True,
    )
