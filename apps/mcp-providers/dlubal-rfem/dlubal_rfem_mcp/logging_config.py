from __future__ import annotations

import hashlib
import json
import logging
import sys
import time
from datetime import datetime, timezone

from fastmcp.server.middleware import Middleware, MiddlewareContext


AUDIT_FIELDS = (
    "tool_name",
    "request_id",
    "argument_schema_hash",
    "status",
    "error_kind",
    "duration_ms",
)

audit_logger = logging.getLogger("dlubal_rfem_mcp.audit")


class JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.fromtimestamp(
                record.created,
                tz=timezone.utc,
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key in AUDIT_FIELDS:
            if hasattr(record, key):
                entry[key] = getattr(record, key)
        return json.dumps(entry, ensure_ascii=False)


def setup_logging(level: str = "INFO", json_output: bool = True) -> None:
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    root.handlers.clear()

    handler = logging.StreamHandler(sys.stdout)
    if json_output:
        handler.setFormatter(JSONFormatter())
    else:
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        )
    root.addHandler(handler)

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)


class ToolAuditMiddleware(Middleware):
    """Emit one redacted record for each non-health MCP tool invocation."""

    def __init__(self, *, excluded_tools: set[str] | None = None) -> None:
        self.excluded_tools = excluded_tools or set()

    async def on_call_tool(self, context: MiddlewareContext, call_next):
        tool_name = context.message.name
        if tool_name in self.excluded_tools:
            return await call_next(context)

        arguments = context.message.arguments or {}
        keys = "\0".join(sorted(str(key) for key in arguments))
        argument_schema_hash = hashlib.sha256(keys.encode("utf-8")).hexdigest()[:16]
        request_id = None
        if context.fastmcp_context is not None:
            request_id = str(getattr(context.fastmcp_context, "request_id", "")) or None

        started = time.monotonic()
        status = "failed"
        error_kind = None
        try:
            result = await call_next(context)
            if result.is_error:
                status = "error"
            elif not result.content and result.structured_content is None:
                status = "empty"
            else:
                status = "completed"
            return result
        except Exception as exc:
            error_kind = type(exc).__name__
            raise
        finally:
            audit_logger.info(
                "MCP tool call",
                extra={
                    "tool_name": tool_name,
                    "request_id": request_id,
                    "argument_schema_hash": argument_schema_hash,
                    "status": status,
                    "error_kind": error_kind,
                    "duration_ms": round((time.monotonic() - started) * 1000),
                },
            )
