from __future__ import annotations

from typing import Any

try:
    from fastmcp.tools import ToolResult
except Exception:

    class ToolResult:  # type: ignore[no-redef]
        def __init__(
            self,
            content: str,
            structured_content: dict[str, Any] | None = None,
            meta: dict[str, Any] | None = None,
        ) -> None:
            self.content = content
            self.structured_content = structured_content or {}
            self.meta = meta or {}


def success_result(
    action: str,
    message: str,
    *,
    data: Any = None,
    warnings: list[dict[str, Any]] | None = None,
    meta: dict[str, Any] | None = None,
) -> ToolResult:
    return ToolResult(
        content=message,
        structured_content={
            "ok": True,
            "action": action,
            "data": data,
            "errors": [],
            "warnings": warnings or [],
        },
        meta=meta or {"connector_id": "rfem"},
    )


def error_result(
    action: str,
    message: str,
    *,
    code: str,
    detail: str,
    data: Any = None,
    meta: dict[str, Any] | None = None,
) -> ToolResult:
    return ToolResult(
        content=message,
        structured_content={
            "ok": False,
            "action": action,
            "error_code": code,
            "data": data,
            "errors": [{"code": code, "message": detail}],
            "warnings": [],
        },
        meta=meta or {"connector_id": "rfem"},
    )
