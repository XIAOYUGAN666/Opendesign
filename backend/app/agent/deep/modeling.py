from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langchain.agents.middleware import ModelRequest, ModelResponse, wrap_model_call

from app.agent.runtime.modeling import build_model
from app.runtime.config import SETTINGS


def resolve_model_name(value: Any, settings: Any = SETTINGS) -> str:
    requested = str(value or "").strip()
    if requested:
        return requested
    return str(getattr(settings, "default_model", "") or "mock:assistant").strip()


@wrap_model_call
def configurable_model(
    request: ModelRequest,
    handler: Callable[[ModelRequest], ModelResponse],
) -> ModelResponse:
    context = getattr(request.runtime, "context", None)
    model_name = resolve_model_name(getattr(context, "model", None), SETTINGS)
    model = build_model(model_name, SETTINGS)
    return handler(request.override(model=model))
