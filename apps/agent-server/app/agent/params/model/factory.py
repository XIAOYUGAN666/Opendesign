from __future__ import annotations

from typing import Any

from langchain.chat_models import init_chat_model

from app.agent.params.model.catalog import BOOTSTRAP_MODEL_ID
from app.agent.params.model.types import ModelId
from app.settings import Settings


def create_model_param(*, settings: Settings) -> Any:
    return create_model(BOOTSTRAP_MODEL_ID, settings)


def create_model(model_id: ModelId, settings: Settings) -> Any:
    provider, model_name = model_id.split(":", maxsplit=1)
    kwargs: dict[str, Any] = {
        "timeout": settings.model_timeout_seconds,
        "max_retries": settings.model_max_retries,
    }
    if provider == "openai":
        kwargs["api_key"] = settings.openai_api_key
        kwargs["temperature"] = 0.2
    if provider == "deepseek":
        kwargs["api_key"] = settings.deepseek_api_key
        kwargs["temperature"] = 0.5
    return init_chat_model(f"{provider}:{model_name}", **kwargs)
