from __future__ import annotations

import logging
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest
from langgraph.config import get_config

from app.agent.params.context_schema import AgentRuntimeContext, ModelId
from app.agent.params.model import resolve_model_selection
from app.settings import Settings


class RuntimeModelMiddleware(AgentMiddleware):
    tools = ()

    def __init__(self, models: dict[ModelId, Any], settings: Settings, logger: logging.Logger) -> None:
        self.models = models
        self.settings = settings
        self.logger = logger

    def _override_request(self, request: ModelRequest) -> ModelRequest:
        context = request.runtime.context
        runtime_context = context if isinstance(context, AgentRuntimeContext) else AgentRuntimeContext()
        selection = resolve_model_selection(runtime_context, self.settings, self.logger)
        model = self.models[selection.model]
        metadata = get_config().setdefault("metadata", {})
        metadata["context.model"] = selection.model
        if selection.reasoning_effort is not None:
            metadata["context.reasoning_effort"] = selection.reasoning_effort
            if selection.reasoning_effort != "none":
                model = model.bind(reasoning_effort=selection.reasoning_effort)
        return request.override(model=model)

    def wrap_model_call(self, request: ModelRequest, handler: Any) -> Any:
        return handler(self._override_request(request))

    async def awrap_model_call(self, request: ModelRequest, handler: Any) -> Any:
        return await handler(self._override_request(request))
