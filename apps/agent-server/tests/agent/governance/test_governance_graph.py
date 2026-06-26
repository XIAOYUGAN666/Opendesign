import pickle

import pytest
from langchain_core.messages import HumanMessage
from langgraph.graph import END, START, StateGraph

from app.agent.capabilities.models import Capability, CapabilityRegistry
from app.agent.governance.graph import create_governance_graph
from app.agent.governance.state import GovernanceState
from app.agent.tools.inventory import ToolInventory
from app.agent.tools.metadata import ToolMetadata
from app.agent.tools.runtime_state import ProviderRuntime, ToolRuntime, ToolRuntimeState


class RecordingHandler:
    def __init__(self, name: str) -> None:
        self.name = name
        self.calls: list[dict[str, object]] = []

    def __call__(self, arguments: dict[str, object]) -> dict[str, object]:
        self.calls.append(arguments)
        if self.name == "dlubal_rfem_get_object":
            return {"no": 1, "length": 1.0, "material": "S235", "section": "IPE 100"}
        return {"status": "complete", "tool": self.name}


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
        "normalize_intent",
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
async def test_governance_graph_interrupts_rfem_write_without_mvp_business_workflow() -> None:
    handlers = {
        "dlubal_rfem_create_model": RecordingHandler("dlubal_rfem_create_model"),
        "dlubal_rfem_create_object_list": RecordingHandler(
            "dlubal_rfem_create_object_list"
        ),
        "dlubal_rfem_get_object": RecordingHandler("dlubal_rfem_get_object"),
    }
    payloads: list[dict] = []

    def approve(payload: dict) -> dict:
        payloads.append(payload)
        return {
            "decisions": [{"type": "approve"}],
            "runtimeRevision": payload["runtimeRevision"],
        }

    graph = create_governance_graph(
        deep_agent=None,
        default_capability_registry=CapabilityRegistry(
            capabilities=[
                Capability(
                    capabilityId="rfem_modeling",
                    providerId="dlubal-rfem-mcp_server",
                    domain="engineering_software",
                    resourceType="desktop_software",
                    actions=["read", "create"],
                    risks=["read", "write", "external_effect"],
                    execution="mcp",
                    profiles={"software": "rfem"},
                )
            ]
        ),
        default_tool_runtime_state=ToolRuntimeState(
            revision=7,
            providers=[
                ProviderRuntime(
                    providerId="dlubal-rfem-mcp_server",
                    status="running",
                )
            ],
            tools=[
                ToolRuntime(
                    toolName="dlubal_rfem_create_model",
                    capabilityId="rfem_modeling",
                    providerId="dlubal-rfem-mcp_server",
                    action="create",
                    risks=["write"],
                    enabled=True,
                    execution="mcp",
                ),
                ToolRuntime(
                    toolName="dlubal_rfem_create_object_list",
                    capabilityId="rfem_modeling",
                    providerId="dlubal-rfem-mcp_server",
                    action="create",
                    risks=["write", "external_effect"],
                    enabled=True,
                    execution="mcp",
                ),
                ToolRuntime(
                    toolName="dlubal_rfem_get_object",
                    capabilityId="rfem_modeling",
                    providerId="dlubal-rfem-mcp_server",
                    action="read",
                    risks=["read"],
                    enabled=True,
                    execution="mcp",
                ),
            ],
        ),
        default_inventory=ToolInventory.from_metadata(
            [
                ToolMetadata(
                    name="dlubal_rfem_create_model",
                    capabilityId="rfem_modeling",
                    providerId="dlubal-rfem-mcp_server",
                    action="create",
                    risks=["write"],
                    execution="mcp",
                    schemaKnownAtStartup=True,
                ),
                ToolMetadata(
                    name="dlubal_rfem_create_object_list",
                    capabilityId="rfem_modeling",
                    providerId="dlubal-rfem-mcp_server",
                    action="create",
                    risks=["write", "external_effect"],
                    execution="mcp",
                    schemaKnownAtStartup=True,
                ),
                ToolMetadata(
                    name="dlubal_rfem_get_object",
                    capabilityId="rfem_modeling",
                    providerId="dlubal-rfem-mcp_server",
                    action="read",
                    risks=["read"],
                    execution="mcp",
                    schemaKnownAtStartup=True,
                ),
            ],
            handlers=handlers,
        ),
        workflow_interrupt=approve,
    )

    result = await graph.ainvoke(
        {"messages": [HumanMessage(content="在 dlubal rfem 中新建一个工字钢梁")]},
        context={
            "modelName": "dynamic",
            "currentDate": "2026-06-26",
            "approvalModeSnapshot": "request_approval",
        },
    )

    assert payloads
    assert payloads[0]["toolName"] == "dlubal_rfem_create_model"
    assert result["errorClass"] is None
    assert result["approvalRequired"] is False
    assert handlers["dlubal_rfem_create_model"].calls
    assert not handlers["dlubal_rfem_create_object_list"].calls
    assert result["finalResponse"] == "软件工作流执行完成。"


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


@pytest.mark.asyncio
async def test_current_lookup_disabled_search_returns_visible_ai_error() -> None:
    graph = create_governance_graph(
        deep_agent=None,
        default_capability_registry=CapabilityRegistry(
            capabilities=[
                Capability(
                    capabilityId="web_search",
                    providerId="opendesign-system",
                    domain="web",
                    resourceType="external_web",
                    actions=["search"],
                    risks=["external_effect"],
                    execution="server",
                )
            ]
        ),
        default_tool_runtime_state=ToolRuntimeState(
            revision=24,
            providers=[
                ProviderRuntime(providerId="opendesign-system", status="running")
            ],
            tools=[
                ToolRuntime(
                    toolName="web_search",
                    capabilityId="web_search",
                    providerId="opendesign-system",
                    action="search",
                    risks=["external_effect"],
                    enabled=False,
                    execution="server",
                )
            ],
        ),
    )

    result = await graph.ainvoke(
        {"messages": [HumanMessage(content="现在南京是什么天气")]},
        context={"modelName": "dynamic", "currentDate": "2026-06-25"},
    )

    assert result["taskClass"] == "current_lookup"
    assert result["route"] == "current_lookup"
    assert result["errorClass"] == "tool_disabled"
    assert {"tool_name": "web_search", "reason": "disabled"} in result[
        "hiddenToolsWithReasons"
    ]
    assert result["messages"][-1].type == "ai"
    assert result["messages"][-1].content == result["finalResponse"]


@pytest.mark.asyncio
async def test_governance_graph_stores_checkpoint_safe_inventory() -> None:
    def local_handler(arguments: dict[str, object]) -> dict[str, object]:
        return arguments

    graph = create_governance_graph(
        deep_agent=None,
        default_capability_registry=CapabilityRegistry(
            capabilities=[
                Capability(
                    capabilityId="web_search",
                    providerId="opendesign-system",
                    domain="web",
                    resourceType="external_web",
                    actions=["search"],
                    risks=["external_effect"],
                    execution="server",
                )
            ]
        ),
        default_tool_runtime_state=ToolRuntimeState(
            revision=24,
            providers=[
                ProviderRuntime(providerId="opendesign-system", status="running")
            ],
            tools=[
                ToolRuntime(
                    toolName="web_search",
                    capabilityId="web_search",
                    providerId="opendesign-system",
                    action="search",
                    risks=["external_effect"],
                    enabled=True,
                    execution="server",
                )
            ],
        ),
        default_inventory=ToolInventory.from_metadata(
            [
                ToolMetadata(
                    name="web_search",
                    capabilityId="web_search",
                    providerId="opendesign-system",
                    action="search",
                    risks=["external_effect"],
                    execution="server",
                    schemaKnownAtStartup=True,
                )
            ],
            handlers={"web_search": local_handler},
        ),
    )

    result = await graph.ainvoke(
        {"messages": [HumanMessage(content="当前有哪些能力可用")]},
        context={"modelName": "dynamic", "currentDate": "2026-06-25"},
    )

    inventory = result["inventory"]
    assert inventory.by_name("web_search").handler is None
    pickle.dumps(inventory)
