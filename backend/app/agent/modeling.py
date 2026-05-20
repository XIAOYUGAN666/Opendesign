from __future__ import annotations

import asyncio
from collections.abc import Sequence
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AnyMessage
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool

from app.runtime.config import AppSettings
from app.runtime.model_factory import build_chat_model, select_model_for_messages


def build_model(model_name: str, settings: AppSettings) -> BaseChatModel:
    if model_name.lower().startswith("mock:"):
        return FakeListChatModel(
            responses=[
                "这是 mock 模型响应。"
                "请在 backend/.env 中设置 DEFAULT_MODEL 为真实模型以启用流式回答。"
            ]
        )
    return build_chat_model(model_name, settings.model_policy)


def candidate_model_names(messages: Sequence[AnyMessage], settings: AppSettings) -> list[str]:
    selected = select_model_for_messages(
        messages=messages,
        model_policy=settings.model_policy,
    )
    if not settings.model_auto_fallback:
        return [selected]

    candidates = [selected]
    for item in settings.model_policy.get("fallback_models", []):
        model_name = str(item).strip()
        if model_name and model_name not in candidates:
            candidates.append(model_name)
    return candidates


def bind_tools(
    model: BaseChatModel,
    tools: Sequence[BaseTool],
) -> Runnable[Any, Any] | BaseChatModel:
    if not tools:
        return model
    return model.bind_tools(list(tools))


async def ainvoke_with_retry(
    runnable: Runnable[Any, Any],
    messages: list[AnyMessage],
    settings: AppSettings,
) -> AnyMessage:
    max_retries = int(settings.model_retry_policy.get("max_retries", 2))
    delay = float(settings.model_retry_policy.get("initial_delay", 1.0))
    backoff = float(settings.model_retry_policy.get("backoff_factor", 2.0))
    max_delay = float(settings.model_retry_policy.get("max_delay", 60.0))

    last_error: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            return await runnable.ainvoke(messages)
        except Exception as exc:  # noqa: BLE001 - preserve retry semantics at graph boundary.
            last_error = exc
            if attempt >= max_retries:
                break
            if delay > 0:
                await asyncio.sleep(min(delay, max_delay))
            delay = min(delay * backoff, max_delay) if backoff > 0 else delay

    if last_error is None:
        raise RuntimeError("模型调用失败")
    raise last_error
