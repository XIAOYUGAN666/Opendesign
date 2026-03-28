from __future__ import annotations

import asyncio
import os


class GeminiAdapter:
    async def generate(self, *, model_name: str, prompt: str, system_prompt: str | None = None) -> str:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
        except ImportError as exc:
            raise RuntimeError("未安装 langchain-google-genai，请先安装后再启用 Gemini provider") from exc

        llm = ChatGoogleGenerativeAI(model=model_name, temperature=0)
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
