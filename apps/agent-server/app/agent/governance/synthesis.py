from __future__ import annotations

from typing import Any

from langchain_core.messages import AIMessage

from app.agent.governance.state import GovernanceState


def synthesize_response(state: GovernanceState) -> dict[str, Any]:
    final_response = state.get("finalResponse")
    if final_response:
        return _final_response_update(state, final_response)
    error_class = state.get("errorClass")
    if error_class:
        return _final_response_update(state, f"请求未执行：{error_class}")
    last_ai = _last_ai_content(state)
    if last_ai:
        return _final_response_update(state, last_ai)
    return _final_response_update(state, "请求未完成：系统没有生成可见回复。")


def _final_response_update(
    state: GovernanceState,
    final_response: str,
) -> dict[str, Any]:
    update: dict[str, Any] = {"finalResponse": final_response}
    if _should_append_ai_message(state, final_response):
        update["messages"] = [AIMessage(content=final_response)]
    return update


def _should_append_ai_message(
    state: GovernanceState,
    final_response: str,
) -> bool:
    messages = state.get("messages", [])
    if not messages:
        return True
    last_message = messages[-1]
    return not (
        getattr(last_message, "type", None) == "ai"
        and getattr(last_message, "content", None) == final_response
    )


def _last_ai_content(state: GovernanceState) -> str:
    for message in reversed(state.get("messages", [])):
        if getattr(message, "type", None) == "ai":
            content = getattr(message, "content", "")
            return content if isinstance(content, str) else str(content)
    return ""
