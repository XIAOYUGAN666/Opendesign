from langchain_core.messages import HumanMessage

from app.agent.governance.classifier import classify_task


def test_classify_current_lookup() -> None:
    assert classify_task([HumanMessage(content="现在南京是什么天气")]) == "current_lookup"


def test_classify_status_query() -> None:
    assert classify_task([HumanMessage(content="当前有哪些能力可用")]) == "status_query"
