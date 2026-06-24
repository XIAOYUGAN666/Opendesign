from langchain_core.messages import HumanMessage

from app.agent.governance.capability_detection import detect_required_capabilities
from app.agent.governance.classifier import classify_task
from app.agent.governance.routing import select_route


def test_current_weather_canary_classifies_as_current_lookup() -> None:
    classification = classify_task([HumanMessage(content="现在南京是什么天气")])
    capabilities = detect_required_capabilities(classification.taskClass)

    assert classification.taskClass == "current_lookup"
    assert classification.reason
    assert capabilities[0].domain == "web"
    assert capabilities[0].actions == ["read"]
    assert capabilities[0].preferredCapabilityIds == ["web_search"]
    assert select_route(classification.taskClass) == "current_lookup"


def test_provider_status_canary_is_deterministic() -> None:
    classification = classify_task([HumanMessage(content="当前有哪些能力可用")])
    capabilities = detect_required_capabilities(classification.taskClass)

    assert classification.taskClass == "status_query"
    assert classification.reason
    assert capabilities[0].domain == "system"
    assert capabilities[0].actions == ["read"]
    assert capabilities[0].preferredCapabilityIds == ["system_status"]
    assert select_route(classification.taskClass) == "provider_status"
