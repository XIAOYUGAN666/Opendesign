from __future__ import annotations

import asyncio
import os


class AnthropicAdapter:
    async def generate(self, *, model_name: str, prompt: str, system_prompt: str | None = None) -> str:
        try:
            from langchain_anthropic import ChatAnthropic
        except ImportError as exc:
            raise RuntimeError("未安装 langchain-anthropic，请先安装后再启用 Anthropic provider") from exc

        llm = ChatAnthropic(model=model_name, temperature=0)
        messages = []
        if system_prompt:
            messages.append(("system", system_prompt))
        messages.append(("user", prompt))

        timeout_seconds = float(os.getenv("LLM_TIMEOUT_SECONDS", "20"))
        result = await asyncio.wait_for(llm.ainvoke(messages), timeout=timeout_seconds)
        content = getattr(result, "content", "")
        if isinstance(content, str):
            return content
        return str(content)
