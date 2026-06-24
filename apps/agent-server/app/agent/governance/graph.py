from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from app.agent.governance.capability_detection import detect_required_capabilities
from app.agent.governance.classifier import classify_task
from app.agent.governance.context import normalize_runtime_context
from app.agent.governance.routing import select_route
from app.agent.governance.state import GovernanceState
from app.agent.workflows.current_lookup import current_lookup_workflow
from app.agent.workflows.deep_agent_route import deep_agent_route
from app.agent.workflows.provider_status import provider_status_workflow


async def _normalize(state: GovernanceState, runtime: Any) -> dict:
    raw_context = getattr(runtime, "context", None)
    return {"runtimeContext": normalize_runtime_context(raw_context)}


async def _classify(state: GovernanceState) -> dict:
    classification = classify_task(state["messages"])
    return {
        "taskClass": classification.taskClass,
        "classificationReason": classification.reason,
        "requiredCapabilities": detect_required_capabilities(classification.taskClass),
    }


async def _route(state: GovernanceState) -> dict:
    return {"route": select_route(state["taskClass"])}


def create_governance_graph(deep_agent: object | None) -> Any:
    async def run_deep_agent(state: GovernanceState) -> dict:
        return await deep_agent_route(state, deep_agent)

    def route_edge(state: GovernanceState) -> str:
        return state["route"]

    graph = StateGraph(GovernanceState)
    graph.add_node("normalize_runtime_context", _normalize)
    graph.add_node("classify_task", _classify)
    graph.add_node("select_route", _route)
    graph.add_node("provider_status", provider_status_workflow)
    graph.add_node("current_lookup", current_lookup_workflow)
    graph.add_node("deep_agent", run_deep_agent)
    graph.add_edge(START, "normalize_runtime_context")
    graph.add_edge("normalize_runtime_context", "classify_task")
    graph.add_edge("classify_task", "select_route")
    graph.add_conditional_edges(
        "select_route",
        route_edge,
        {
            "provider_status": "provider_status",
            "current_lookup": "current_lookup",
            "deep_agent": "deep_agent",
        },
    )
    graph.add_edge("provider_status", END)
    graph.add_edge("current_lookup", END)
    graph.add_edge("deep_agent", END)
    return graph.compile()
