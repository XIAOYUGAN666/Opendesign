from __future__ import annotations

import json
from typing import Any

from langchain.chat_models import init_chat_model


def _normalize_content(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        chunks: list[str] = []
        for item in content:
            if isinstance(item, dict) and "text" in item:
                chunks.append(str(item["text"]))
            else:
                chunks.append(str(item))
        return "\n".join(chunks).strip()
    return str(content)


class ModelRouter:
    async def generate(self, model: str, user_input: str, tool_results: list[dict[str, Any]]) -> str:
        if model.startswith("mock:"):
            return self._mock_response(user_input=user_input, tool_results=tool_results)

        llm = init_chat_model(model)
        payload = [
            {
                "role": "system",
                "content": "你是结构设计与规范问答助手。请基于工具结果给出明确结论和下一步建议。",
            },
            {"role": "user", "content": user_input},
            {
                "role": "system",
                "content": f"工具结果(JSON): {json.dumps(tool_results, ensure_ascii=False)}",
            },
        ]
        message = await llm.ainvoke(payload)
        content = getattr(message, "text", None)
        if content:
            return str(content)
        return _normalize_content(getattr(message, "content", ""))

    def _mock_response(self, user_input: str, tool_results: list[dict[str, Any]]) -> str:
        summary = ["已基于新架构执行任务编排。", f"用户输入: {user_input}"]
        if tool_results:
            summary.append(f"工具调用数量: {len(tool_results)}")
            for idx, result in enumerate(tool_results, start=1):
                summary.append(
                    f"{idx}. {result.get('server')}/{result.get('tool')} -> {result.get('status')}"
                )
        else:
            summary.append("本轮未命中工具调用，返回模型直答。")
        summary.append("如需切换模型或 MCP 服务，请在请求中传 model / tool_calls。")
        return "\n".join(summary)


MODEL_ROUTER = ModelRouter()
