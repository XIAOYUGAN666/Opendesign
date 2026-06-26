from __future__ import annotations

from typing import Literal, TypeAlias

from langchain_core.language_models import BaseChatModel
from langchain_deepseek import ChatDeepSeek
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from app.settings import Settings


ConcreteModelId: TypeAlias = Literal[
    "openai:gpt-5.4-2026-03-05",
    "openai:gpt-5.4-mini-2026-03-17",
    "openai:gpt-5.4-nano-2026-03-17",
    "deepseek:deepseek-v4-flash",
    "deepseek:deepseek-v4-pro",
]
ModelId: TypeAlias = ConcreteModelId | Literal["dynamic"]

MODEL_IDS: tuple[ConcreteModelId, ...] = (
    "openai:gpt-5.4-2026-03-05",
    "openai:gpt-5.4-mini-2026-03-17",
    "openai:gpt-5.4-nano-2026-03-17",
    "deepseek:deepseek-v4-flash",
    "deepseek:deepseek-v4-pro",
)
DEFAULT_MODEL_ID: ConcreteModelId = "deepseek:deepseek-v4-flash"


class AgentRuntimeContext(BaseModel):
    modelName: ModelId = "dynamic"
    currentDate: str | None = None
    timezone: str = "Asia/Shanghai"
    locale: str = "zh-CN"
    workspaceId: str | None = None
    threadId: str | None = None
    userLocation: str | None = None
    toolMode: Literal["auto", "off", "search", "all"] = "auto"
    approvalModeSnapshot: Literal[
        "request_approval",
        "auto_approve",
        "full_access",
    ] = "request_approval"
    environment: Literal["development", "production"] = "development"


def create_model(model_id: ConcreteModelId, settings: Settings) -> BaseChatModel:
    provider, model_name = model_id.split(":", maxsplit=1)
    common = {
        "model": model_name,
        "timeout": settings.model_timeout_seconds,
        "max_retries": settings.model_max_retries,
    }
    if provider == "openai":
        return ChatOpenAI(api_key=settings.openai_api_key, **common)
    return ChatDeepSeek(api_key=settings.deepseek_api_key, **common)


def create_model_catalog(settings: Settings) -> dict[ConcreteModelId, BaseChatModel]:
    return {model_id: create_model(model_id, settings) for model_id in MODEL_IDS}
