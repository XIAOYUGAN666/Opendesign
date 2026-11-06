from __future__ import annotations

from typing import Any

from langchain.chat_models import init_chat_model
from app.agent.params.model.deepseek_responses import DeepSeekResponses

from app.agent.params.model.catalog import BOOTSTRAP_MODEL_ID, MODEL_INIT_KWARGS
from app.agent.params.model.environment import MissingModelEnvironmentError, ModelEnvironment
from app.agent.params.model.types import ModelId


def create_model_param(*, model_environment: ModelEnvironment) -> Any:
    if model_environment.deepseek_api_key.strip():
        return create_model(BOOTSTRAP_MODEL_ID, model_environment)
    # Keep the existing fixed bootstrap provider even when its credential is
    # absent. The SDK credential callback fails if that model is actually used.
    return DeepSeekResponses(
        model=BOOTSTRAP_MODEL_ID.split(":", maxsplit=1)[1],
        api_key=model_environment.deepseek_api_key,
        **dict(MODEL_INIT_KWARGS[BOOTSTRAP_MODEL_ID]),
    )


def create_model(model_id: ModelId, model_environment: ModelEnvironment) -> Any:
    provider, provider_model_id = model_id.split(":", maxsplit=1)
    kwargs: dict[str, Any] = dict(MODEL_INIT_KWARGS[model_id])
    key = model_environment.openai_api_key if provider == "openai" else model_environment.deepseek_api_key
    if not key.strip():
        raise MissingModelEnvironmentError(("OPENAI_API_KEY" if provider == "openai" else "DEEPSEEK_API_KEY",))
    if provider == "openai":
        kwargs["api_key"] = model_environment.openai_api_key
    if provider == "deepseek":
        kwargs["api_key"] = model_environment.deepseek_api_key
        return DeepSeekResponses(model=provider_model_id, **kwargs)
    return init_chat_model(model_id, **kwargs)
