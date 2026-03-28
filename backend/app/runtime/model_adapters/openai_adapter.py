from __future__ import annotations

import asyncio
import os

from langchain_openai import ChatOpenAI


class OpenAIAdapter:
    """OpenAI 模型适配器。"""

    @staticmethod
    def _resolve_timeout_seconds(prompt: str, model_name: str) -> float:
        normal_timeout = float(os.getenv("OPENAI_TIMEOUT_SECONDS", os.getenv("LLM_TIMEOUT_SECONDS", "20")))
        complex_timeout = float(
            os.getenv("OPENAI_COMPLEX_TIMEOUT_SECONDS", os.getenv("LLM_COMPLEX_TIMEOUT_SECONDS", "45"))
        )
        complex_chars = int(os.getenv("LLM_COMPLEX_PROMPT_CHARS", "800"))
        timeout_seconds = complex_timeout if len(prompt) >= complex_chars else normal_timeout

        gpt5_min_timeout = float(os.getenv("OPENAI_GPT5_MIN_TIMEOUT_SECONDS", "60"))
        if model_name.lower().startswith("gpt-5"):
            return max(timeout_seconds, gpt5_min_timeout)
        return timeout_seconds

    async def generate(self, *, model_name: str, prompt: str, system_prompt: str | None = None) -> str:
        llm = ChatOpenAI(model=model_name, temperature=0)
        messages = []
        if system_prompt:
            messages.append(("system", system_prompt))
        messages.append(("user", prompt))
        timeout_seconds = self._resolve_timeout_seconds(prompt, model_name)
        result = await asyncio.wait_for(llm.ainvoke(messages), timeout=timeout_seconds)
        content = getattr(result, "content", "")
        if isinstance(content, str):
            return content
        return str(content)
