from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import datetime
from zoneinfo import ZoneInfo

from langchain.agents.middleware import (
    AgentMiddleware,
    ModelRequest,
    ModelResponse,
    wrap_model_call,
)
from langchain_core.messages import SystemMessage

from app.agent.params.middleware.runtime_context import coerce_runtime_context


def _current_user_local_datetime(time_zone: ZoneInfo) -> datetime:
    return datetime.now(time_zone)


def create_current_user_time_middleware() -> AgentMiddleware:
    @wrap_model_call
    async def current_user_time(
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        context = coerce_runtime_context(request.runtime.context)
        if context.user_time_zone is None:
            return await handler(request)

        time_zone = ZoneInfo(context.user_time_zone)
        local_datetime = _current_user_local_datetime(time_zone)
        time_block = (
            "Current user-local time:\n"
            f"- local_datetime: {local_datetime.isoformat()}\n"
            f"- time_zone: {context.user_time_zone}"
        )
        system_message = request.system_message or SystemMessage(content=[])
        new_system_message = SystemMessage(
            content=[
                *system_message.content_blocks,
                {"type": "text", "text": time_block},
            ]
        )
        return await handler(request.override(system_message=new_system_message))

    return current_user_time
