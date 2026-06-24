from __future__ import annotations

from langchain_core.messages import BaseMessage

from app.agent.models import AgentRuntimeContext

CURRENT_MARKERS = ("当前", "实时", "现在", "最新")


def build_current_lookup_query(
    user_text: str,
    runtime_context: AgentRuntimeContext,
) -> str:
    text = user_text.strip()
    if "当前" in text or "实时" in text:
        return text
    if "现在" in text or "最新" in text:
        return f"{text} 当前"
    if runtime_context.currentDate:
        return f"{text} {runtime_context.currentDate} 当前"
    return f"{text} 当前"


def last_user_text(messages: list[BaseMessage]) -> str:
    for message in reversed(messages):
        if message.type == "human":
            return str(message.content)
    return ""
