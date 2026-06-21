from __future__ import annotations

import logging
from time import perf_counter
from typing import Any

from langchain.agents.middleware import wrap_tool_call


def create_tool_observability(logger: logging.Logger):
    @wrap_tool_call
    async def log_tool_call(request: Any, handler: Any):
        tool_name = request.tool_call["name"]
        started = perf_counter()
        logger.info("tool_call", extra={"tool_name": tool_name, "tool_status": "running"})
        try:
            result = await handler(request)
        except Exception:
            logger.exception(
                "tool_call",
                extra={
                    "tool_name": tool_name,
                    "tool_status": "error",
                    "duration_ms": round((perf_counter() - started) * 1000, 2),
                },
            )
            raise
        logger.info(
            "tool_call",
            extra={
                "tool_name": tool_name,
                "tool_status": "complete",
                "duration_ms": round((perf_counter() - started) * 1000, 2),
            },
        )
        return result

    return log_tool_call
