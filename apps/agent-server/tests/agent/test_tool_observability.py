from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.agent.tool_observability import create_tool_observability


@pytest.mark.asyncio
async def test_tool_observability_logs_running_and_complete() -> None:
    logger = MagicMock()
    request = SimpleNamespace(tool_call={"name": "tavily_search"})
    handler = AsyncMock(return_value="result")
    middleware = create_tool_observability(logger)

    result = await middleware.awrap_tool_call(request, handler)

    assert result == "result"
    assert logger.info.call_args_list[0].args == ("tool_call",)
    assert logger.info.call_args_list[0].kwargs["extra"] == {
        "tool_name": "tavily_search",
        "tool_status": "running",
    }
    complete = logger.info.call_args_list[1].kwargs["extra"]
    assert complete["tool_name"] == "tavily_search"
    assert complete["tool_status"] == "complete"
    assert complete["duration_ms"] >= 0


@pytest.mark.asyncio
async def test_tool_observability_logs_error_and_reraises() -> None:
    logger = MagicMock()
    request = SimpleNamespace(tool_call={"name": "tavily_search"})
    handler = AsyncMock(side_effect=RuntimeError("tool failed"))
    middleware = create_tool_observability(logger)

    with pytest.raises(RuntimeError, match="tool failed"):
        await middleware.awrap_tool_call(request, handler)

    assert logger.info.call_args_list[0].kwargs["extra"] == {
        "tool_name": "tavily_search",
        "tool_status": "running",
    }
    error = logger.exception.call_args.kwargs["extra"]
    assert error["tool_name"] == "tavily_search"
    assert error["tool_status"] == "error"
    assert error["duration_ms"] >= 0
