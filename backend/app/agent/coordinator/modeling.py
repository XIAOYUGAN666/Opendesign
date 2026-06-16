"""
模型配置与路由中间件。

提供了 `ConfigurableModelMiddleware`，允许在 Agent 运行过程中
根据上下文（Context）或系统设置动态解析和切换底层大语言模型（LLM），
实现灵活的模型路由能力。
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain.chat_models import init_chat_model

from app.platform.config import SETTINGS


def resolve_model_name(value: Any, settings: Any = SETTINGS) -> str:
    requested = str(value or "").strip()
    if requested:
        return requested
    return str(getattr(settings, "default_model", "") or "openai:gpt-5.4-mini").strip()


class ConfigurableModelMiddleware(AgentMiddleware):
    """
    动态模型路由中间件。

    允许在 Agent 执行的每个流转步骤中，根据当前的上下文 `context.model` 或系统默认配置，
    动态覆盖底层的大语言模型（LLM）实例。这使得系统具备根据任务难度动态切换模型的能力。
    """
    def _with_runtime_model(self, request: ModelRequest) -> ModelRequest:
        context = getattr(request.runtime, "context", None)
        if isinstance(context, dict):
            raw_model = context.get("model")
        else:
            raw_model = getattr(context, "model", None)
        model_name = resolve_model_name(raw_model, SETTINGS)
        model = init_chat_model(model_name)
        return request.override(model=model)

    def wrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], ModelResponse],
    ) -> ModelResponse:
        return handler(self._with_runtime_model(request))

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Any],
    ) -> ModelResponse:
        return await handler(self._with_runtime_model(request))


configurable_model = ConfigurableModelMiddleware()
