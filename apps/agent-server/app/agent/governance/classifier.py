from __future__ import annotations

from langchain_core.messages import BaseMessage

from app.agent.policy.models import TaskClass

CURRENT_LOOKUP_TERMS = ("现在", "当前", "今天", "实时", "最新", "天气", "汇率")
STATUS_TERMS = ("能力", "工具", "provider", "mcp", "状态", "可用", "启用")


def _last_user_text(messages: list[BaseMessage]) -> str:
    for message in reversed(messages):
        if message.type == "human":
            return str(message.content)
    return ""


def classify_task(messages: list[BaseMessage]) -> TaskClass:
    text = _last_user_text(messages).lower()
    if any(term in text for term in STATUS_TERMS):
        return "status_query"
    if any(term in text for term in CURRENT_LOOKUP_TERMS):
        return "current_lookup"
    return "unknown"
