import pytest
from langchain_core.messages import HumanMessage

from app.agent.governance.graph import create_governance_graph


@pytest.mark.asyncio
async def test_governance_graph_routes_status_query_without_tool_calls() -> None:
    graph = create_governance_graph(deep_agent=None)
    result = await graph.ainvoke(
        {"messages": [HumanMessage(content="当前有哪些能力可用")]},
        context={"modelName": "dynamic", "currentDate": "2026-06-23"},
    )

    assert result["taskClass"] == "status_query"
    assert result["classificationReason"]
    assert result["requiredCapabilities"][0].domain == "system"
    assert result["route"] == "provider_status"
