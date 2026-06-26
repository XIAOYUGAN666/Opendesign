from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.agent.capabilities.models import Capability, CapabilityRegistry
from app.agent.governance.capability_detection import (
    RequiredCapability,
    detect_required_capabilities,
)
from app.agent.governance.classifier import classify_task
from app.agent.governance.context import normalize_runtime_context
from app.agent.governance.intent import normalize_intent
from app.agent.governance.routing import select_workflow_profile
from app.agent.governance.state import GovernanceState
from app.agent.governance.synthesis import synthesize_response
from app.agent.governance.trace import build_trace_contract
from app.agent.policy.resolver import load_builtin_harness_policy, resolve_policy
from app.agent.policy.models import HarnessPolicy
from app.agent.tools.runtime_state import ProviderRuntime, ToolRuntime, ToolRuntimeState
from app.agent.tools.executor import GovernedToolExecutor
from app.agent.tools.inventory import ToolInventory
from app.agent.tools.visibility import resolve_tool_visibility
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


async def _normalize_intent(state: GovernanceState) -> dict:
    intent = normalize_intent(state["messages"])
    return {
        "normalizedIntent": intent,
        "taskDepth": str(intent.get("taskDepth") or ""),
        "nodeOrder": _mark(state, "normalize_intent"),
    }


async def _detect_required_capabilities(state: GovernanceState) -> dict:
    return {
        "requiredCapabilities": detect_required_capabilities(
            state["taskClass"],
            normalized_intent=state.get("normalizedIntent"),
        ),
        "nodeOrder": _mark(state, "detect_required_capabilities"),
    }


async def _resolve_harness_policy(state: GovernanceState) -> dict:
    policy = resolve_policy(state["taskClass"], load_builtin_harness_policy())
    return {
        "policy": policy,
        "nodeOrder": _mark(state, "resolve_harness_policy"),
    }


async def _resolve_visible_tools(
    state: GovernanceState,
    *,
    default_capability_registry: CapabilityRegistry | None = None,
    default_tool_runtime_state: ToolRuntimeState | None = None,
    default_inventory: ToolInventory | None = None,
) -> dict:
    capabilities = _capability_registry(state, default_capability_registry)
    runtime = _tool_runtime_state(state, default_tool_runtime_state)
    policy = state["policy"]
    inventory = state.get("inventory")
    if not isinstance(inventory, ToolInventory):
        inventory = default_inventory
    visibility = resolve_tool_visibility(
        capabilities,
        runtime,
        policy,
        inventory if isinstance(inventory, ToolInventory) else None,
    )
    visible_tools, hidden_tools = _filter_visibility_by_required_capabilities(
        visibility.visibleToolNames,
        visibility.hiddenToolsWithReasons,
        capabilities,
        runtime,
        state.get("requiredCapabilities", []),
    )
    return {
        "capabilityRegistry": capabilities,
        "toolRuntimeState": runtime,
        "inventory": inventory.without_handlers()
        if isinstance(inventory, ToolInventory)
        else inventory,
        "visibleToolNames": visible_tools,
        "hiddenToolsWithReasons": hidden_tools,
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


async def _run_selected_route(
    state: GovernanceState,
    deep_agent: object | None,
    *,
    default_capability_registry: CapabilityRegistry | None = None,
    default_tool_runtime_state: ToolRuntimeState | None = None,
    default_inventory: ToolInventory | None = None,
    workflow_interrupt: Callable[[dict[str, Any]], Any] | None = interrupt,
) -> dict:
    route = state["route"]
    workflow_state = _workflow_state(
        state,
        default_capability_registry=default_capability_registry,
        default_tool_runtime_state=default_tool_runtime_state,
        default_inventory=default_inventory,
    )
    if route == "provider_status":
        result = await provider_status_workflow(workflow_state)
    elif route == "current_lookup":
        result = await current_lookup_workflow(workflow_state)
    elif route == "software_read":
        result = await software_read_workflow(workflow_state)
    elif route == "software_write":
        result = await software_write_workflow(
            workflow_state,
            interrupt_func=workflow_interrupt,
        )
    elif route == "software_execute":
        result = await software_execute_workflow(
            workflow_state,
            interrupt_func=workflow_interrupt,
        )
    elif route == "software_export":
        result = await software_export_workflow(
            workflow_state,
            interrupt_func=workflow_interrupt,
        )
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
        "trace": build_trace_contract(state),
        "nodeOrder": _mark(state, "finalize_trace"),
    }


def create_governance_graph(
    deep_agent: object | None,
    *,
    default_capability_registry: CapabilityRegistry | None = None,
    default_tool_runtime_state: ToolRuntimeState | None = None,
    default_inventory: ToolInventory | None = None,
    workflow_interrupt: Callable[[dict[str, Any]], Any] | None = interrupt,
) -> Any:
    async def resolve_visible_tools(state: GovernanceState) -> dict:
        return await _resolve_visible_tools(
            state,
            default_capability_registry=default_capability_registry,
            default_tool_runtime_state=default_tool_runtime_state,
            default_inventory=default_inventory,
        )

    async def run_selected_route(state: GovernanceState) -> dict:
        return await _run_selected_route(
            state,
            deep_agent,
            default_capability_registry=default_capability_registry,
            default_tool_runtime_state=default_tool_runtime_state,
            default_inventory=default_inventory,
            workflow_interrupt=workflow_interrupt,
        )

    def route_after_selected_route(state: GovernanceState) -> str:
        if state.get("route") == "deep_agent" and deep_agent is not None:
            return DEEP_AGENT_ROUTE_NODE
        return "synthesize_response"

    graph = StateGraph(GovernanceState)
    graph.add_node("normalize_runtime_context", _normalize)
    graph.add_node("normalize_intent", _normalize_intent)
    graph.add_node("classify_task", _classify)
    graph.add_node("detect_required_capabilities", _detect_required_capabilities)
    graph.add_node("resolve_harness_policy", _resolve_harness_policy)
    graph.add_node("resolve_visible_tools", resolve_visible_tools)
    graph.add_node("select_workflow", _select_workflow)
    graph.add_node("run_selected_route", run_selected_route)
    if deep_agent is not None:
        graph.add_node(DEEP_AGENT_ROUTE_NODE, deep_agent)
    graph.add_node("synthesize_response", _synthesize)
    graph.add_node("finalize_trace", _finalize_trace)
    graph.add_edge(START, "normalize_runtime_context")
    graph.add_edge("normalize_runtime_context", "normalize_intent")
    graph.add_edge("normalize_intent", "classify_task")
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


def _workflow_state(
    state: GovernanceState,
    *,
    default_capability_registry: CapabilityRegistry | None = None,
    default_tool_runtime_state: ToolRuntimeState | None = None,
    default_inventory: ToolInventory | None = None,
) -> dict[str, Any]:
    workflow_state = dict(state)
    executor = _workflow_executor(
        state,
        default_capability_registry=default_capability_registry,
        default_tool_runtime_state=default_tool_runtime_state,
        default_inventory=default_inventory,
    )
    if executor is not None:
        workflow_state["executor"] = executor
    return workflow_state


def _workflow_executor(
    state: GovernanceState,
    *,
    default_capability_registry: CapabilityRegistry | None = None,
    default_tool_runtime_state: ToolRuntimeState | None = None,
    default_inventory: ToolInventory | None = None,
) -> GovernedToolExecutor | None:
    if state.get("executor") is not None:
        return None
    policy = state.get("policy")
    if not isinstance(policy, HarnessPolicy):
        return None
    inventory = default_inventory if isinstance(default_inventory, ToolInventory) else None
    if inventory is None:
        state_inventory = state.get("inventory")
        inventory = state_inventory if isinstance(state_inventory, ToolInventory) else None
    if inventory is None:
        return None

    return GovernedToolExecutor(
        inventory=inventory,
        read_capabilities=lambda: _capability_registry(
            state,
            default_capability_registry,
        ),
        read_runtime=lambda: _tool_runtime_state(state, default_tool_runtime_state),
        policy=policy,
        tool_call_counts=state.get("toolCallCounts", {}),
    )


def _capability_registry(
    state: GovernanceState,
    default_capability_registry: CapabilityRegistry | None = None,
) -> CapabilityRegistry:
    registry = state.get("capabilityRegistry")
    if isinstance(registry, CapabilityRegistry):
        return registry
    if default_capability_registry is not None:
        return default_capability_registry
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
                actions=["search"],
                risks=["external_effect"],
                execution="server",
            ),
        ]
    )


def _tool_runtime_state(
    state: GovernanceState,
    default_tool_runtime_state: ToolRuntimeState | None = None,
) -> ToolRuntimeState:
    runtime = state.get("toolRuntimeState")
    if isinstance(runtime, ToolRuntimeState):
        return runtime
    if default_tool_runtime_state is not None:
        return default_tool_runtime_state
    return ToolRuntimeState(
        revision=1,
        providers=[ProviderRuntime(providerId="opendesign-system", status="running")],
        tools=[
            ToolRuntime(
                toolName="read_system_status",
                capabilityId="system_status",
                providerId="opendesign-system",
                action="read",
                risks=["read"],
                enabled=True,
                execution="server",
            ),
            ToolRuntime(
                toolName="web_search",
                capabilityId="web_search",
                providerId="opendesign-system",
                action="search",
                risks=["external_effect"],
                enabled=True,
                execution="server",
            ),
        ],
    )


def _filter_visibility_by_required_capabilities(
    visible_tool_names: list[str],
    hidden_tools: list[dict[str, str]],
    capabilities: CapabilityRegistry,
    runtime: ToolRuntimeState,
    required_capabilities: list[RequiredCapability],
) -> tuple[list[str], list[dict[str, str]]]:
    if not required_capabilities:
        return visible_tool_names, hidden_tools

    visible: list[str] = []
    hidden = list(hidden_tools)
    runtime_by_name = {tool.toolName: tool for tool in runtime.tools}
    for tool_name in visible_tool_names:
        runtime_tool = runtime_by_name.get(tool_name)
        if runtime_tool is None:
            hidden.append({"tool_name": tool_name, "reason": "tool_runtime_missing"})
            continue
        try:
            capability = capabilities.by_id(runtime_tool.capabilityId)
        except KeyError:
            hidden.append({"tool_name": tool_name, "reason": "missing_capability_metadata"})
            continue
        if _capability_matches_required(capability, required_capabilities):
            visible.append(tool_name)
        else:
            hidden.append({"tool_name": tool_name, "reason": "capability_not_required"})
    return visible, hidden


def _capability_matches_required(
    capability: Capability,
    required_capabilities: list[RequiredCapability],
) -> bool:
    for required in required_capabilities:
        if capability.domain != required.domain:
            continue
        if not set(required.actions).intersection(set(capability.actions)):
            continue
        return True
    return False
