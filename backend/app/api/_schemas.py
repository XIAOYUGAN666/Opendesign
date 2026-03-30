from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, model_validator


class ApiError(BaseModel):
    code: str
    message: str
    retryable: bool | None = None
    details: dict[str, Any] | None = None


class ApiResponse(BaseModel):
    success: bool
    data: dict[str, Any] | None = None
    error: ApiError | None = None
    trace_id: str | None = None

    @model_validator(mode="after")
    def _validate_shape(self) -> "ApiResponse":
        if self.success and self.error is not None:
            raise ValueError("success response must not include error")
        if not self.success and self.error is None:
            raise ValueError("error response must include error")
        return self


class Pagination(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=200)
    total: int = Field(default=0, ge=0)


def success_response(*, data: dict[str, Any], trace_id: str | None = None) -> ApiResponse:
    return ApiResponse(success=True, data=data, error=None, trace_id=trace_id)


def error_response(
    *,
    code: str,
    message: str,
    retryable: bool | None = None,
    details: dict[str, Any] | None = None,
    trace_id: str | None = None,
) -> ApiResponse:
    return ApiResponse(
        success=False,
        data=None,
        error=ApiError(code=code, message=message, retryable=retryable, details=details),
        trace_id=trace_id,
    )
