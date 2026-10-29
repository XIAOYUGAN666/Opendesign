from __future__ import annotations

from typing import Any

from langchain.chat_models import init_chat_model
from langchain_openai import ChatOpenAI

from app.agent.params.model.catalog import BOOTSTRAP_MODEL_ID, MODEL_INIT_KWARGS
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.model.types import ModelId


def create_model_param(*, model_environment: ModelEnvironment) -> Any:
    return create_model(BOOTSTRAP_MODEL_ID, model_environment)


def create_model(model_id: ModelId, model_environment: ModelEnvironment) -> Any:
    provider, provider_model_id = model_id.split(":", maxsplit=1)
    kwargs: dict[str, Any] = dict(MODEL_INIT_KWARGS[model_id])
    if provider == "openai":
        kwargs["api_key"] = model_environment.openai_api_key
    if provider == "deepseek":
        kwargs["api_key"] = model_environment.deepseek_api_key
        kwargs["base_url"] = "https://api.deepseek.com"
        # The official adapter does not map DeepSeek's plaintext reasoning
        # stream events. Buffering uses its public invoke path and preserves
        # the complete Responses items in the returned AIMessage.
        kwargs["disable_streaming"] = True
        return ChatOpenAI(model=provider_model_id, **kwargs)
    return init_chat_model(model_id, **kwargs)
