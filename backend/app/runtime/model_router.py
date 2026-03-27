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
    async def generate(
        self,
        *,
        model: str,
        user_input: str,
        tool_results: list[dict[str, Any]],
        planned_tool_calls: list[dict[str, Any]] | None = None,
        model_policy: dict[str, Any] | None = None,
    ) -> str:
        policy = model_policy or {}
        selected_model = self._select_model(
            requested_model=model,
            user_input=user_input,
            tool_results=tool_results,
            planned_tool_calls=planned_tool_calls or [],
            policy=policy,
        )

        candidates = self._build_candidate_models(selected_model=selected_model, policy=policy)
        last_error: Exception | None = None

        for candidate in candidates:
            try:
                return await self._invoke_model(
                    model=candidate,
                    user_input=user_input,
                    tool_results=tool_results,
                )
            except Exception as exc:
                last_error = exc

        return self._mock_response(
            user_input=user_input,
            tool_results=tool_results,
            fallback_error=str(last_error) if last_error else None,
        )

    def _select_model(
        self,
        *,
        requested_model: str,
        user_input: str,
        tool_results: list[dict[str, Any]],
        planned_tool_calls: list[dict[str, Any]],
        policy: dict[str, Any],
    ) -> str:
        requested = requested_model.strip()
        if requested and requested not in {"auto", "auto:default"}:
            return requested

        complexity = policy.get("complexity", {}) if isinstance(policy.get("complexity", {}), dict) else {}
        input_chars_threshold = int(complexity.get("input_chars_threshold", 120))
        tool_results_threshold = int(complexity.get("tool_results_threshold", 2))
        tool_calls_threshold = int(complexity.get("tool_calls_threshold", 2))

        is_complex = (
            len(user_input) >= input_chars_threshold
            or len(tool_results) >= tool_results_threshold
            or len(planned_tool_calls) >= tool_calls_threshold
        )

        if is_complex:
            return str(policy.get("complex_model", policy.get("default_model", requested or "mock:assistant")))
        return str(policy.get("default_model", requested or "mock:assistant"))

    def _build_candidate_models(self, *, selected_model: str, policy: dict[str, Any]) -> list[str]:
        candidates: list[str] = []
        if selected_model:
            candidates.append(selected_model)

        fallbacks = policy.get("fallback_models", [])
        if isinstance(fallbacks, list):
            for item in fallbacks:
                name = str(item).strip()
                if name and name not in candidates:
                    candidates.append(name)

        if "mock:assistant" not in candidates:
            candidates.append("mock:assistant")
        return candidates

    async def _invoke_model(
        self,
        *,
        model: str,
        user_input: str,
        tool_results: list[dict[str, Any]],
    ) -> str:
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

    def _mock_response(
        self,
        user_input: str,
        tool_results: list[dict[str, Any]],
        fallback_error: str | None = None,
    ) -> str:
        summary = ["已基于新架构执行任务编排。", f"用户输入: {user_input}"]
        if tool_results:
            summary.append(f"工具调用数量: {len(tool_results)}")
            for idx, result in enumerate(tool_results, start=1):
                summary.append(
                    f"{idx}. {result.get('server')}/{result.get('tool')} -> {result.get('status')}"
                )
        else:
            summary.append("本轮未命中工具调用，返回模型直答。")
        if fallback_error:
            summary.append(f"模型调用失败后已降级: {fallback_error}")
        summary.append("如需切换模型或 MCP 服务，请在请求中传 model / tool_calls。")
        return "\n".join(summary)


MODEL_ROUTER = ModelRouter()
