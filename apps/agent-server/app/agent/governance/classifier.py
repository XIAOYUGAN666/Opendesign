from __future__ import annotations

from collections.abc import Callable

from langchain_core.messages import BaseMessage
from pydantic import BaseModel

from app.agent.policy.models import TaskClass

CURRENT_LOOKUP_DATA_TERMS = ("天气", "汇率", "股价", "价格", "新闻")
CURRENT_LOOKUP_TIME_TERMS = ("现在", "当前", "今天", "实时", "最新")
STATUS_TERMS = ("能力", "工具", "provider", "mcp", "状态", "可用", "启用")
HIGH_RISK_ACTION_TERMS = (
    "删除",
    "修改",
    "创建",
    "建造",
    "生成",
    "执行",
    "导出",
    "写入",
    "保存",
    "更新",
)
MODEL_MUTATION_TERMS = ("模型", "rfem", "dlubal")
ENGINEERING_SOFTWARE_TERMS = ("工程软件", "结构软件", "rfem", "dlubal")
READ_ACTION_TERMS = ("读取", "查看", "获取", "检查")
WRITE_ACTION_TERMS = ("新建", "创建", "建造", "生成", "修改", "更新", "建立")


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
    if _is_clear_software_read(text):
        return TaskClassification(
            taskClass="software_read",
            reason="rule: clear engineering software read",
        )
    if _is_clear_software_write(text):
        return TaskClassification(
            taskClass="software_write",
            reason=_software_write_reason(text),
        )
    if fallback_classifier is not None:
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
    if _needs_structured_classification(text):
        return TaskClassification(
            taskClass="unknown",
            reason="fallback unavailable",
        )
    return TaskClassification(
        taskClass="general_chat",
        reason="rule: low risk open task",
    )


def _is_clear_current_lookup(text: str) -> bool:
    if any(term in text for term in CURRENT_LOOKUP_DATA_TERMS):
        return True
    return any(term in text for term in CURRENT_LOOKUP_TIME_TERMS) and any(
        term in text for term in ("多少", "什么", "查询", "搜索", "发生")
    )


def _needs_structured_classification(text: str) -> bool:
    if any(term in text for term in HIGH_RISK_ACTION_TERMS):
        return True
    return "设计" in text and any(term in text for term in MODEL_MUTATION_TERMS)


def _is_clear_software_read(text: str) -> bool:
    return any(term in text for term in ENGINEERING_SOFTWARE_TERMS) and any(
        term in text for term in READ_ACTION_TERMS
    )


def _is_clear_software_write(text: str) -> bool:
    return any(term in text for term in ENGINEERING_SOFTWARE_TERMS) and any(
        term in text for term in WRITE_ACTION_TERMS
    )


def _software_write_reason(text: str) -> str:
    if "rfem" in text or "dlubal" in text:
        return "rule: clear rfem engineering software write"
    return "rule: clear engineering software write"
