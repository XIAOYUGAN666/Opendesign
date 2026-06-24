from __future__ import annotations

from collections.abc import Callable

from langchain_core.messages import BaseMessage
from pydantic import BaseModel

from app.agent.policy.models import TaskClass

CURRENT_LOOKUP_DATA_TERMS = ("天气", "汇率", "股价", "价格", "新闻")
CURRENT_LOOKUP_TIME_TERMS = ("现在", "当前", "今天", "实时", "最新")
STATUS_TERMS = ("能力", "工具", "provider", "mcp", "状态", "可用", "启用")


class TaskClassification(BaseModel):
    taskClass: TaskClass
    reason: str


def _last_user_text(messages: list[BaseMessage]) -> str:
    for message in reversed(messages):
        if message.type == "human":
            return str(message.content)
    return ""


def classify_task(
    messages: list[BaseMessage],
    *,
    fallback_classifier: Callable[[str], TaskClassification | TaskClass] | None = None,
) -> TaskClassification:
    original_text = _last_user_text(messages)
    text = original_text.lower()
    if any(term in text for term in STATUS_TERMS):
        return TaskClassification(
            taskClass="status_query",
            reason="rule: clear status query",
        )
    if _is_clear_current_lookup(text):
        return TaskClassification(
            taskClass="current_lookup",
            reason="rule: clear current lookup query",
        )
    if fallback_classifier is None:
        return TaskClassification(
            taskClass="unknown",
            reason="fallback unavailable",
        )
    try:
        result = fallback_classifier(original_text)
    except Exception as exc:
        return TaskClassification(
            taskClass="unknown",
            reason=f"classification failed: {exc}",
        )
    if isinstance(result, TaskClassification):
        return result
    return TaskClassification(taskClass=result, reason="structured fallback")


def _is_clear_current_lookup(text: str) -> bool:
    if any(term in text for term in CURRENT_LOOKUP_DATA_TERMS):
        return True
    return any(term in text for term in CURRENT_LOOKUP_TIME_TERMS) and any(
        term in text for term in ("多少", "什么", "查询", "搜索", "发生")
    )
