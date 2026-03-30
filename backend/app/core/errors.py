from __future__ import annotations

from dataclasses import dataclass

from fastapi import HTTPException, status


@dataclass(slots=True)
class AppErrorCode:
    code: str
    message: str
    http_status: int


INVALID_REQUEST = AppErrorCode("INVALID_REQUEST", "请求参数无效", status.HTTP_400_BAD_REQUEST)
UNAUTHORIZED = AppErrorCode("UNAUTHORIZED", "未授权", status.HTTP_401_UNAUTHORIZED)
FORBIDDEN_SCOPE = AppErrorCode("FORBIDDEN_SCOPE", "权限范围不足", status.HTTP_403_FORBIDDEN)
NON_RETRYABLE_PERMISSION = AppErrorCode(
    "NON_RETRYABLE_PERMISSION",
    "权限不足，禁止访问",
    status.HTTP_403_FORBIDDEN,
)
TASK_NOT_FOUND = AppErrorCode("TASK_NOT_FOUND", "任务不存在", status.HTTP_404_NOT_FOUND)
TASK_NOT_RETRYABLE = AppErrorCode("TASK_NOT_RETRYABLE", "任务当前不可重试", status.HTTP_400_BAD_REQUEST)
RETRY_IN_PROGRESS = AppErrorCode("RETRY_IN_PROGRESS", "任务正在重试中", status.HTTP_409_CONFLICT)
TENANT_SCOPE_CONFLICT = AppErrorCode("TENANT_SCOPE_CONFLICT", "租户范围冲突", status.HTTP_409_CONFLICT)
RATE_LIMITED = AppErrorCode("RATE_LIMITED", "触发限流", status.HTTP_429_TOO_MANY_REQUESTS)
PROVIDER_TIMEOUT = AppErrorCode("PROVIDER_TIMEOUT", "模型调用超时", status.HTTP_504_GATEWAY_TIMEOUT)
PROVIDER_UNAVAILABLE = AppErrorCode("PROVIDER_UNAVAILABLE", "模型服务不可用", status.HTTP_503_SERVICE_UNAVAILABLE)
INTERNAL_ERROR = AppErrorCode("INTERNAL_ERROR", "内部错误", status.HTTP_500_INTERNAL_SERVER_ERROR)


def raise_http_error(error: AppErrorCode, *, message: str | None = None) -> None:
    raise HTTPException(
        status_code=error.http_status,
        detail={"code": error.code, "message": message or error.message},
    )
