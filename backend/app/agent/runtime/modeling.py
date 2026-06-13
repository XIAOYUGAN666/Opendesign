from __future__ import annotations

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AnyMessage
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool

from app.agent.runtime.recovery import (
    is_retryable_model_error,
    retry_after_seconds,
    retry_delay_seconds,
)
from app.runtime.config import AppSettings
from app.runtime.model_factory import build_chat_model, select_model_for_messages
from app.runtime.model_registry import is_model_available, normalize_model_selection


class ToolBindableFakeListChatModel(FakeListChatModel):
    def bind_tools(
        self,
        tools: Sequence[BaseTool],
        **kwargs: Any,
    ) -> BaseChatModel:
        return self


@dataclass(frozen=True, slots=True)
class ModelCandidate:
    model_id: str
    reason: str


@dataclass(frozen=True, slots=True)
class ModelRoute:
    selection: dict[str, str]
    requested_model_id: str
    candidates: list[ModelCandidate]


def _model_policy_with_output_limit(
    model_policy: dict[str, Any],
    model_name: str,
    output_token_limit: int | None,
) -> dict[str, Any]:
    if output_token_limit is None:
        return model_policy

    policy = dict(model_policy)
    raw_params = policy.get("model_params", {})
    model_params = dict(raw_params) if isinstance(raw_params, dict) else {}
    exact_params = dict(model_params.get(model_name, {}))
    exact_params["max_tokens"] = output_token_limit
    model_params[model_name] = exact_params
    policy["model_params"] = model_params
    return policy


def build_model(
    model_name: str,
    settings: AppSettings,
    *,
    output_token_limit: int | None = None,
) -> BaseChatModel:
    if model_name.lower().startswith("mock:"):
        return ToolBindableFakeListChatModel(
            responses=[
                "这是 mock 模型响应。"
                "请在 backend/.env 中设置 DEFAULT_MODEL 为真实模型以启用流式回答。"
            ]
        )
    model_policy = _model_policy_with_output_limit(
        settings.model_policy,
        model_name,
        output_token_limit,
    )
    return build_chat_model(model_name, model_policy)


def _auto_reason(selected: str, settings: AppSettings) -> str:
    complex_model = str(settings.model_policy.get("complex_model") or "").strip()
    return "auto-complex" if selected == complex_model else "auto-default"


def candidate_model_route(
    messages: Sequence[AnyMessage],
    settings: AppSettings,
    model_selection: Any = None,
) -> ModelRoute:
    selection = normalize_model_selection(model_selection)
    if selection["mode"] == "manual" and is_model_available(selection["model_id"]):
        selected = selection["model_id"]
        first = ModelCandidate(model_id=selected, reason="manual")
    else:
        selection = {"mode": "auto"}
        selected = select_model_for_messages(
            messages=messages,
            model_policy=settings.model_policy,
        )
        first = ModelCandidate(model_id=selected, reason=_auto_reason(selected, settings))

    candidates = [first]
    if getattr(settings, "model_auto_fallback", False):
        for item in settings.model_policy.get("fallback_models", []):
            model_name = str(item).strip()
            if model_name and model_name not in [
                candidate.model_id for candidate in candidates
            ]:
                candidates.append(ModelCandidate(model_id=model_name, reason="fallback"))

    return ModelRoute(
        selection=selection,
        requested_model_id=selected,
        candidates=candidates,
    )


def candidate_model_names(messages: Sequence[AnyMessage], settings: AppSettings) -> list[str]:
    route = candidate_model_route(messages, settings)
    return [candidate.model_id for candidate in route.candidates]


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
    initial_delay = float(settings.model_retry_policy.get("initial_delay", 1.0))
    backoff = float(settings.model_retry_policy.get("backoff_factor", 2.0))
    max_delay = float(settings.model_retry_policy.get("max_delay", 60.0))
    jitter = bool(settings.model_retry_policy.get("jitter", True))

    last_error: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            return await runnable.ainvoke(messages)
        except Exception as exc:  # noqa: BLE001 - preserve retry semantics at graph boundary.
            last_error = exc
            if attempt >= max_retries or not is_retryable_model_error(exc):
                break
            delay = retry_delay_seconds(
                attempt=attempt,
                initial_delay=initial_delay,
                backoff_factor=backoff,
                max_delay=max_delay,
                retry_after=retry_after_seconds(exc),
                jitter=jitter,
            )
            if delay > 0:
                await asyncio.sleep(delay)

    if last_error is None:
        raise RuntimeError("模型调用失败")
    raise last_error
