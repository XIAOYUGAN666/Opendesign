from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest
from langchain.chat_models import init_chat_model
from langgraph.config import get_config

from app.agent.mainline.schemas import MainlineRuntimeContext, ModelId, ReasoningEffort
from app.settings import Settings


MODEL_IDS: tuple[ModelId, ...] = (
    "openai:gpt-5.4-2026-03-05",
    "openai:gpt-5.4-mini-2026-03-17",
    "openai:gpt-5.4-nano-2026-03-17",
    "deepseek:deepseek-v4-flash",
    "deepseek:deepseek-v4-pro",
)
DEFAULT_MODEL_ID: ModelId = "openai:gpt-5.4-mini-2026-03-17"

OPENAI_EFFORTS: dict[ModelId, set[ReasoningEffort]] = {
    "openai:gpt-5.4-2026-03-05": {"none", "low", "medium", "high", "xhigh"},
    "openai:gpt-5.4-mini-2026-03-17": {"none", "low", "medium", "high", "xhigh"},
    "openai:gpt-5.4-nano-2026-03-17": {"none", "low", "medium", "high"},
    "deepseek:deepseek-v4-flash": set(),
    "deepseek:deepseek-v4-pro": set(),
}


@dataclass(frozen=True)
class ModelSelection:
    model: ModelId
    reasoning_effort: ReasoningEffort | None


def create_enabled_model_catalog(settings: Settings) -> dict[ModelId, Any]:
    return {
        model_id: create_model(model_id, settings)
        for model_id in MODEL_IDS
        if model_id in settings.enabled_model_ids
    }


def create_model(model_id: ModelId, settings: Settings) -> Any:
    provider, model_name = model_id.split(":", maxsplit=1)
    kwargs: dict[str, Any] = {
        "timeout": settings.model_timeout_seconds,
        "max_retries": settings.model_max_retries,
    }
    if provider == "openai":
        kwargs["api_key"] = settings.openai_api_key
    if provider == "deepseek":
        kwargs["api_key"] = settings.deepseek_api_key
    return init_chat_model(f"{provider}:{model_name}", **kwargs)


def resolve_model_selection(
    context: MainlineRuntimeContext,
    settings: Settings,
    logger: logging.Logger,
) -> ModelSelection:
    enabled = tuple(model for model in MODEL_IDS if model in settings.enabled_model_ids)
    default = settings.default_model_id if settings.default_model_id in enabled else DEFAULT_MODEL_ID
    requested = context.model
    model = requested if requested in enabled else default
    if requested is not None and requested != model:
        logger.info(
            "model_selection_fallback",
            extra={"requested_model": requested, "resolved_model": model},
        )
    effort = context.reasoning_effort
    allowed_efforts = OPENAI_EFFORTS.get(model, set())
    if effort not in allowed_efforts:
        effort = None
    return ModelSelection(model=model, reasoning_effort=effort)


class RuntimeModelMiddleware(AgentMiddleware):
    tools = ()

    def __init__(self, models: dict[ModelId, Any], settings: Settings, logger: logging.Logger) -> None:
        self.models = models
        self.settings = settings
        self.logger = logger

    def _override_request(self, request: ModelRequest) -> ModelRequest:
        context = request.runtime.context
        runtime_context = context if isinstance(context, MainlineRuntimeContext) else MainlineRuntimeContext()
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
