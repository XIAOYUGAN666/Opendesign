from langchain_core.messages import HumanMessage

from app.agent.governance.capability_detection import detect_required_capabilities
from app.agent.governance.classifier import classify_task
from app.agent.governance.routing import select_route


def test_current_weather_canary_classifies_as_current_lookup() -> None:
    task_class = classify_task([HumanMessage(content="现在南京是什么天气")])

    assert task_class == "current_lookup"
    assert detect_required_capabilities(task_class) == ["web_search"]
    assert select_route(task_class) == "current_lookup"


def test_provider_status_canary_is_deterministic() -> None:
    task_class = classify_task([HumanMessage(content="当前有哪些能力可用")])

    assert task_class == "status_query"
    assert detect_required_capabilities(task_class) == ["system_status"]
    assert select_route(task_class) == "provider_status"
