from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from app.agent.capabilities.models import Capability, CapabilityRegistry
from app.agent.governance.capability_detection import detect_required_capabilities
from app.agent.governance.classifier import classify_task
from app.agent.governance.context import normalize_runtime_context
from app.agent.governance.routing import select_workflow_profile
from app.agent.governance.state import GovernanceState
from app.agent.governance.synthesis import synthesize_response
from app.agent.policy.resolver import load_builtin_harness_policy, resolve_policy
from app.agent.tools.runtime_state import ProviderRuntime, ToolRuntime, ToolRuntimeState
from app.agent.tools.visibility import resolve_visible_tool_names
from app.agent.workflows.current_lookup import current_lookup_workflow
from app.agent.workflows.deep_agent_route import DEEP_AGENT_ROUTE_NODE
from app.agent.workflows.provider_status import provider_status_workflow
from app.agent.workflows.registry import load_default_workflow_registry
from app.agent.workflows.software_execute import software_execute_workflow
from app.agent.workflows.software_export import software_export_workflow
from app.agent.workflows.software_read import software_read_workflow
from app.agent.workflows.software_write import software_write_workflow


async def _normalize(state: GovernanceState, runtime: Any) -> dict:
    raw_context = getattr(runtime, "context", None)
    return {
        "runtimeContext": normalize_runtime_context(raw_context),
        "nodeOrder": _mark(state, "normalize_runtime_context"),
    }


async def _classify(state: GovernanceState) -> dict:
    classification = classify_task(state["messages"])
    return {
        "taskClass": classification.taskClass,
        "classificationReason": classification.reason,
        "nodeOrder": _mark(state, "classify_task"),
    }


async def _detect_required_capabilities(state: GovernanceState) -> dict:
    return {
        "requiredCapabilities": detect_required_capabilities(state["taskClass"]),
        "nodeOrder": _mark(state, "detect_required_capabilities"),
    }


async def _resolve_harness_policy(state: GovernanceState) -> dict:
    policy = resolve_policy(state["taskClass"], load_builtin_harness_policy())
    return {
        "policy": policy,
        "nodeOrder": _mark(state, "resolve_harness_policy"),
    }


async def _resolve_visible_tools(state: GovernanceState) -> dict:
    capabilities = _capability_registry(state)
    runtime = _tool_runtime_state(state)
    policy = state["policy"]
    return {
        "capabilityRegistry": capabilities,
        "toolRuntimeState": runtime,
        "visibleToolNames": resolve_visible_tool_names(capabilities, runtime, policy),
        "providerRuntimeRevision": runtime.revision,
        "nodeOrder": _mark(state, "resolve_visible_tools"),
    }


async def _select_workflow(state: GovernanceState) -> dict:
    selection = select_workflow_profile(
        task_class=state["taskClass"],
        required_capabilities=state.get("requiredCapabilities", []),
        policy=state["policy"],
        workflows=load_default_workflow_registry(),
        capabilities=state["capabilityRegistry"],
    )
    return {
        "route": selection.route,
        "workflowProfile": selection.workflowProfile,
        "workflowSelectionReason": selection.reason,
        "errorClass": selection.errorClass,
        "nodeOrder": _mark(state, "select_workflow"),
    }


async def _run_selected_route(state: GovernanceState, deep_agent: object | None) -> dict:
    route = state["route"]
    if route == "provider_status":
        result = await provider_status_workflow(state)
    elif route == "current_lookup":
        result = await current_lookup_workflow(state)
    elif route == "software_read":
        result = await software_read_workflow(state)
    elif route == "software_write":
        result = await software_write_workflow(state)
    elif route == "software_execute":
        result = await software_execute_workflow(state)
    elif route == "software_export":
        result = await software_export_workflow(state)
    elif route == "deep_agent":
        result = (
            {}
            if deep_agent is not None
            else {"finalResponse": "该任务需要 Deep Agent route，但当前未装配 Deep Agent。"}
        )
    else:
        result = {
            "finalResponse": "该请求需要更多信息或能力接入后才能执行。",
        }
    result["nodeOrder"] = _mark(state, "run_selected_route")
    return result


async def _synthesize(state: GovernanceState) -> dict:
    result = synthesize_response(state)
    result["nodeOrder"] = _mark(state, "synthesize_response")
    return result


async def _finalize_trace(state: GovernanceState) -> dict:
    return {
        "trace": {
            "task_class": state.get("taskClass"),
            "classification_reason": state.get("classificationReason"),
            "route": state.get("route"),
            "workflow_profile": state.get("workflowProfile"),
            "workflow_selection_reason": state.get("workflowSelectionReason"),
            "visible_tools": state.get("visibleToolNames", []),
            "tool_call_counts": state.get("toolCallCounts", {}),
            "error_class": state.get("errorClass"),
            "provider_runtime_revision": state.get("providerRuntimeRevision", 0),
        },
        "nodeOrder": _mark(state, "finalize_trace"),
    }


def create_governance_graph(deep_agent: object | None) -> Any:
    async def run_selected_route(state: GovernanceState) -> dict:
        return await _run_selected_route(state, deep_agent)

    def route_after_selected_route(state: GovernanceState) -> str:
        if state.get("route") == "deep_agent" and deep_agent is not None:
            return DEEP_AGENT_ROUTE_NODE
        return "synthesize_response"

    graph = StateGraph(GovernanceState)
    graph.add_node("normalize_runtime_context", _normalize)
    graph.add_node("classify_task", _classify)
    graph.add_node("detect_required_capabilities", _detect_required_capabilities)
    graph.add_node("resolve_harness_policy", _resolve_harness_policy)
    graph.add_node("resolve_visible_tools", _resolve_visible_tools)
    graph.add_node("select_workflow", _select_workflow)
    graph.add_node("run_selected_route", run_selected_route)
    if deep_agent is not None:
        graph.add_node(DEEP_AGENT_ROUTE_NODE, deep_agent)
    graph.add_node("synthesize_response", _synthesize)
    graph.add_node("finalize_trace", _finalize_trace)
    graph.add_edge(START, "normalize_runtime_context")
    graph.add_edge("normalize_runtime_context", "classify_task")
    graph.add_edge("classify_task", "detect_required_capabilities")
    graph.add_edge("detect_required_capabilities", "resolve_harness_policy")
    graph.add_edge("resolve_harness_policy", "resolve_visible_tools")
    graph.add_edge("resolve_visible_tools", "select_workflow")
    graph.add_edge("select_workflow", "run_selected_route")
    if deep_agent is not None:
        graph.add_conditional_edges(
            "run_selected_route",
            route_after_selected_route,
            [DEEP_AGENT_ROUTE_NODE, "synthesize_response"],
        )
        graph.add_edge(DEEP_AGENT_ROUTE_NODE, "synthesize_response")
    else:
        graph.add_edge("run_selected_route", "synthesize_response")
    graph.add_edge("synthesize_response", "finalize_trace")
    graph.add_edge("finalize_trace", END)
    return graph.compile()


def _mark(state: GovernanceState, node_name: str) -> list[str]:
    return [*state.get("nodeOrder", []), node_name]


def _capability_registry(state: GovernanceState) -> CapabilityRegistry:
    registry = state.get("capabilityRegistry")
    if isinstance(registry, CapabilityRegistry):
        return registry
    return CapabilityRegistry(
        capabilities=[
            Capability(
                capabilityId="system_status",
                providerId="opendesign-system",
                domain="system",
                resourceType="runtime_status",
                actions=["read"],
                risks=["read"],
                execution="server",
            ),
            Capability(
                capabilityId="web_search",
                providerId="opendesign-system",
                domain="web",
                resourceType="external_web",
                actions=["read"],
                risks=["read"],
                execution="server",
            ),
        ]
    )


def _tool_runtime_state(state: GovernanceState) -> ToolRuntimeState:
    runtime = state.get("toolRuntimeState")
    if isinstance(runtime, ToolRuntimeState):
        return runtime
    return ToolRuntimeState(
        revision=1,
        providers=[ProviderRuntime(providerId="opendesign-system", status="running")],
        tools=[
            ToolRuntime(
                toolName="read_system_status",
                capabilityId="system_status",
                providerId="opendesign-system",
                enabled=True,
                execution="server",
            ),
            ToolRuntime(
                toolName="web_search",
                capabilityId="web_search",
                providerId="opendesign-system",
                enabled=True,
                execution="server",
            ),
        ],
    )
