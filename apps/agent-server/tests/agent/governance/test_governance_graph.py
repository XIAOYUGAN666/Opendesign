import pytest
from langchain_core.messages import HumanMessage
from langgraph.graph import END, START, StateGraph

from app.agent.governance.graph import create_governance_graph
from app.agent.governance.state import GovernanceState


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
    assert result["workflowProfile"] == "provider_status"
    assert result["nodeOrder"] == [
        "normalize_runtime_context",
        "classify_task",
        "detect_required_capabilities",
        "resolve_harness_policy",
        "resolve_visible_tools",
        "select_workflow",
        "run_selected_route",
        "synthesize_response",
        "finalize_trace",
    ]
    assert result["trace"]["task_class"] == "status_query"
    assert result["trace"]["route"] == "deterministic"
    assert result["trace"]["workflow_profile"] == "provider_status"


@pytest.mark.asyncio
async def test_governance_graph_does_not_execute_unknown_high_risk_task() -> None:
    graph = create_governance_graph(deep_agent=None)
    result = await graph.ainvoke(
        {"messages": [HumanMessage(content="帮我删除工程模型")]},
        context={"modelName": "dynamic", "currentDate": "2026-06-23"},
    )

    assert result["taskClass"] == "unknown"
    assert result["route"] == "ask_user"
    assert result["errorClass"] is None
    assert "Deep Agent" not in result["finalResponse"]


@pytest.mark.asyncio
async def test_governance_graph_mounts_deep_agent_as_subgraph_route() -> None:
    async def deep_agent_step(state: GovernanceState) -> dict:
        assert state["route"] == "deep_agent"
        assert state["visibleToolNames"] == []
        return {"finalResponse": "deep agent handled open task"}

    deep_agent_subgraph = (
        StateGraph(GovernanceState)
        .add_node("agent_step", deep_agent_step)
        .add_edge(START, "agent_step")
        .add_edge("agent_step", END)
        .compile()
    )
    graph = create_governance_graph(deep_agent=deep_agent_subgraph)

    result = await graph.ainvoke(
        {"messages": [HumanMessage(content="请解释一下木结构设计原则")]},
        context={"modelName": "dynamic", "currentDate": "2026-06-23"},
    )

    assert result["taskClass"] == "general_chat"
    assert result["route"] == "deep_agent"
    assert result["finalResponse"] == "deep agent handled open task"
