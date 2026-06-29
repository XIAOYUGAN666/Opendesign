from __future__ import annotations

import logging
from typing import Callable

from langchain.agents.middleware import ModelRequest, ModelResponse, wrap_model_call
from langgraph.config import get_config

from app.agent.params.context_schema.schema import AgentRuntimeContext
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.model.factory import create_model
from app.agent.params.model.selection import ModelSelection, resolve_model_selection


def _reasoning_bind_kwargs(selection: ModelSelection) -> dict[str, object]:
    effort = selection.reasoning_effort
    if effort is None or effort == "none":
        return {}

    provider, _ = selection.model.split(":", maxsplit=1)
    if provider == "openai":
        return {"reasoning": {"effort": effort, "summary": "auto"}}
    if provider == "deepseek":
        return {"reasoning_effort": effort}
    return {}


def _coerce_runtime_context(value: object) -> object:
    if isinstance(value, AgentRuntimeContext):
        return value
    if value is None or isinstance(value, dict):
        return AgentRuntimeContext.model_validate(value or {})
    return value


def create_runtime_model_middleware(
    model_environment: ModelEnvironment,
    logger: logging.Logger,
):
    @wrap_model_call
    def dynamic_model_switcher(
        request: ModelRequest,
        handler: Callable[[ModelRequest], ModelResponse],
    ) -> ModelResponse:
        runtime_context = _coerce_runtime_context(request.runtime.context)
        selection = resolve_model_selection(runtime_context, logger)
        model = create_model(selection.model, model_environment)
        metadata = get_config().setdefault("metadata", {})
        metadata["context.model"] = selection.model
        metadata.pop("context.reasoning_effort", None)
        if selection.reasoning_effort is not None:
            metadata["context.reasoning_effort"] = selection.reasoning_effort
            bind_kwargs = _reasoning_bind_kwargs(selection)
            if bind_kwargs:
                model = model.bind(**bind_kwargs)
        return request.override(model=model)

    return dynamic_model_switcher
