from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse

from app.agent.runtime.modeling import build_model
from app.runtime.config import SETTINGS


def resolve_model_name(value: Any, settings: Any = SETTINGS) -> str:
    requested = str(value or "").strip()
    if requested:
        return requested
    return str(getattr(settings, "default_model", "") or "mock:assistant").strip()


class ConfigurableModelMiddleware(AgentMiddleware):
    def _with_runtime_model(self, request: ModelRequest) -> ModelRequest:
        context = getattr(request.runtime, "context", None)
        model_name = resolve_model_name(getattr(context, "model", None), SETTINGS)
        model = build_model(model_name, SETTINGS)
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
