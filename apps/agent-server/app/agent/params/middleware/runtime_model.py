from __future__ import annotations

import logging
from typing import Callable

from langchain.agents.middleware import ModelRequest, ModelResponse, wrap_model_call
from langgraph.config import get_config

from app.agent.params.context_schema.schema import AgentRuntimeContext
from app.agent.params.model.factory import create_model
from app.agent.params.model.selection import resolve_model_selection
from app.settings import Settings


def _coerce_runtime_context(value: object) -> object:
    if isinstance(value, AgentRuntimeContext):
        return value
    if value is None or isinstance(value, dict):
        return AgentRuntimeContext.model_validate(value or {})
    return value


def create_runtime_model_middleware(settings: Settings, logger: logging.Logger):
    @wrap_model_call
    def dynamic_model_switcher(
        request: ModelRequest,
        handler: Callable[[ModelRequest], ModelResponse],
    ) -> ModelResponse:
        runtime_context = _coerce_runtime_context(request.runtime.context)
        selection = resolve_model_selection(runtime_context, settings, logger)
        model = create_model(selection.model, settings)
        metadata = get_config().setdefault("metadata", {})
        metadata["context.model"] = selection.model
        metadata.pop("context.reasoning_effort", None)
        if selection.reasoning_effort is not None:
            metadata["context.reasoning_effort"] = selection.reasoning_effort
            if selection.reasoning_effort != "none":
                model = model.bind(reasoning_effort=selection.reasoning_effort)
        return request.override(model=model)

    return dynamic_model_switcher
