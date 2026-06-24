from langchain_core.messages import HumanMessage

from app.agent.governance.classifier import TaskClassification, classify_task


def test_classify_current_lookup() -> None:
    result = classify_task([HumanMessage(content="现在南京是什么天气")])
    assert result.taskClass == "current_lookup"
    assert "current" in result.reason


def test_classify_status_query() -> None:
    result = classify_task([HumanMessage(content="当前有哪些能力可用")])
    assert result.taskClass == "status_query"
    assert "status" in result.reason


def test_current_lookup_rule_requires_clear_live_data_intent() -> None:
    result = classify_task([HumanMessage(content="今天帮我设计一个 RFEM 木结构模型")])
    assert result.taskClass == "unknown"
    assert "fallback unavailable" in result.reason


def test_low_risk_open_task_defaults_to_general_chat() -> None:
    result = classify_task([HumanMessage(content="请解释一下木结构设计原则")])

    assert result.taskClass == "general_chat"
    assert "low risk" in result.reason


def test_structured_fallback_classifier_is_used_for_non_rule_tasks() -> None:
    def fallback(text: str) -> TaskClassification:
        assert text == "读取当前 RFEM 模型信息"
        return TaskClassification(taskClass="software_read", reason="structured fallback")

    result = classify_task(
        [HumanMessage(content="读取当前 RFEM 模型信息")],
        fallback_classifier=fallback,
    )

    assert result.taskClass == "software_read"
    assert result.reason == "structured fallback"


def test_fallback_classifier_failure_returns_unknown() -> None:
    def fallback(text: str) -> TaskClassification:
        raise RuntimeError("model unavailable")

    result = classify_task(
        [HumanMessage(content="帮我修改模型")],
        fallback_classifier=fallback,
    )

    assert result.taskClass == "unknown"
    assert "classification failed" in result.reason
