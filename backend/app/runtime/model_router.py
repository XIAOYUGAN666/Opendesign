from __future__ import annotations

import os

from app.core.errors import PROVIDER_UNAVAILABLE, raise_http_error
from app.runtime.config import SETTINGS
from app.runtime.model_adapters.anthropic_adapter import AnthropicAdapter
from app.runtime.model_adapters.gemini_adapter import GeminiAdapter
from app.runtime.model_adapters.openai_adapter import OpenAIAdapter


class ModelRouter:
    def __init__(self) -> None:
        self._openai = OpenAIAdapter()
        self._anthropic = AnthropicAdapter()
        self._gemini = GeminiAdapter()

    @staticmethod
    def _parse_model(model: str) -> tuple[str, str]:
        raw = model.strip()
        if not raw:
            return "openai", "gpt-4.1-mini"
        if ":" in raw:
            provider, model_name = raw.split(":", 1)
            return provider.strip().lower(), model_name.strip()
        return "openai", raw

    @staticmethod
    def _fallback_candidates(requested_model: str) -> list[str]:
        # Comma-separated list like: openai:gpt-4.1-mini,anthropic:claude-3-5-sonnet-latest
        raw = os.getenv("MODEL_PROVIDER_FALLBACKS", "").strip()
        items: list[str] = []
        if raw:
            for part in raw.split(","):
                name = part.strip()
                if name and name not in items:
                    items.append(name)

        default_model = (
            os.getenv("MODEL_PROVIDER_DEFAULT", "").strip()
            or os.getenv("DEFAULT_MODEL", "").strip()
            or "openai:gpt-4.1-mini"
        )
        if default_model not in items:
            items.append(default_model)
        if requested_model in items:
            items = [m for m in items if m != requested_model]
        return items

    async def _dispatch(self, *, provider: str, model_name: str, user_input: str) -> str:
        if provider == "openai":
            return await self._openai.generate(
                model_name=model_name,
                prompt=user_input,
                system_prompt="你是专业工程助手，请给出结构化、可执行的答案。",
            )

        if provider == "anthropic":
            return await self._anthropic.generate(
                model_name=model_name,
                prompt=user_input,
                system_prompt="你是专业工程助手，请给出结构化、可执行的答案。",
            )

        if provider in {"google", "gemini"}:
            return await self._gemini.generate(
                model_name=model_name,
                prompt=user_input,
                system_prompt="你是专业工程助手，请给出结构化、可执行的答案。",
            )

        raise_http_error(PROVIDER_UNAVAILABLE, message=f"未知模型提供方: {provider}")

    async def generate(self, *, model: str, user_input: str) -> str:
        requested_model = model.strip() or "openai:gpt-4.1-mini"
        provider, model_name = self._parse_model(requested_model)

        try:
            return await self._dispatch(provider=provider, model_name=model_name, user_input=user_input)
        except Exception:
            # 生产策略默认关闭自动回退：主模型失败即失败，并交由上层提供手动重试。
            if not SETTINGS.model_auto_fallback:
                raise_http_error(PROVIDER_UNAVAILABLE, message="主模型调用失败（已禁用自动回退）")

            for candidate in self._fallback_candidates(requested_model):
                fallback_provider, fallback_model = self._parse_model(candidate)
                try:
                    return await self._dispatch(
                        provider=fallback_provider,
                        model_name=fallback_model,
                        user_input=user_input,
                    )
                except Exception:
                    continue
            raise_http_error(PROVIDER_UNAVAILABLE, message="所有可用模型均不可达")


MODEL_ROUTER = ModelRouter()
