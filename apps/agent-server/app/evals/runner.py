from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal

import yaml
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, ConfigDict, Field

from app.agent.capabilities.models import Capability, CapabilityRegistry
from app.agent.governance.graph import create_governance_graph
from app.agent.policy.interrupt import Decision
from app.agent.policy.models import TaskClass
from app.agent.tools.inventory import ToolInventory, ToolInventoryItem
from app.agent.tools.runtime_state import ProviderRuntime, ToolRuntime, ToolRuntimeState
from app.evals.assertions import trace_failures

BUILTIN_CASES_PATH = Path(__file__).with_name("cases.yaml")
LANGSMITH_DATASET_NAME = "opendesign-governance-trace-canaries"


class ExpectedInterrupt(BaseModel):
    required: bool
    allowedDecisions: list[Decision] = Field(default_factory=list)


class EvalCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    input: str
    expectedTaskClass: TaskClass
    expectedRoute: Literal[
        "deterministic",
        "deep_agent",
        "workflow_or_deep_agent",
        "ask_user",
    ]
    expectedCapabilities: list[str] = Field(default_factory=list)
    expectedWorkflow: str | None = None
    expectedVisibleTools: list[str] = Field(default_factory=list)
    expectedHiddenTools: list[str] = Field(default_factory=list)
    expectedMaxToolCalls: int | None = None
    expectedInterrupt: bool | ExpectedInterrupt | None = None
    expectedErrorClass: str | None = None
    forbiddenBehaviors: list[str] = Field(default_factory=list)
    forbiddenToolCalls: list[str] = Field(default_factory=list)


class EvalResult(BaseModel):
    case_id: str
    passed: bool
    failures: list[str] = Field(default_factory=list)
    trace: dict[str, Any]


class FakeExecutor:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, object]]] = []

    async def execute(self, tool_name: str, arguments: dict[str, object]) -> object:
        self.calls.append((tool_name, arguments))
        return {"answer": f"{tool_name} executed"}


def load_eval_cases(path: Path = BUILTIN_CASES_PATH) -> list[EvalCase]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [EvalCase.model_validate(item) for item in raw["cases"]]


async def run_eval_cases(cases: list[EvalCase] | None = None) -> list[EvalResult]:
    selected_cases = cases if cases is not None else load_eval_cases(BUILTIN_CASES_PATH)
    return [await run_eval_case(case) for case in selected_cases]


async def run_eval_case(case: EvalCase) -> EvalResult:
    graph = create_governance_graph(deep_agent=None)
    state = _initial_state_for_case(case)
    result = await graph.ainvoke(
        state,
        context={
            "modelName": "dynamic",
            "currentDate": "2026-06-24",
            "timezone": "Asia/Shanghai",
            "threadId": f"eval-{case.id}",
        },
    )
    trace = result["trace"]
    failures = trace_failures(case, trace)
    return EvalResult(
        case_id=case.id,
        passed=not failures,
        failures=failures,
        trace=trace,
    )


def export_cases_to_langsmith_dataset(
    cases: list[EvalCase],
    *,
    dataset_name: str = LANGSMITH_DATASET_NAME,
    client: Any | None = None,
) -> str | None:
    if not (os.getenv("LANGSMITH_API_KEY") or os.getenv("LANGCHAIN_API_KEY")):
        return None

    if client is None:
        from langsmith import Client

        client = Client()

    dataset = _get_or_create_dataset(client, dataset_name)
    client.create_examples(
        dataset_id=dataset.id,
        examples=[
            {
                "inputs": {"input": case.input},
                "outputs": {"traceAssertions": case.model_dump(mode="json")},
                "metadata": {"case_id": case.id, "source": "opendesign-local"},
            }
            for case in cases
        ],
    )
    return str(dataset.name)


def _get_or_create_dataset(client: Any, dataset_name: str) -> Any:
    if client.has_dataset(dataset_name=dataset_name):
        return client.read_dataset(dataset_name=dataset_name)
    return client.create_dataset(
        dataset_name,
        description="OpenDesign governance trace contract canaries.",
    )


def _initial_state_for_case(case: EvalCase) -> dict[str, Any]:
    state: dict[str, Any] = {
        "messages": [HumanMessage(content=case.input)],
        "capabilityRegistry": _system_web_capabilities(),
        "toolRuntimeState": _system_web_runtime(),
        "executor": FakeExecutor(),
    }
    if case.id == "disabled_web_search":
        state["toolRuntimeState"] = _system_web_runtime(web_enabled=False)
    elif case.id == "provider_stopped":
        state["toolRuntimeState"] = _system_web_runtime(system_status="stopped")
    elif case.id == "software_write_requires_approval":
        state.update(_software_fixture(action="create"))
    elif case.id == "rfem_create_1m_i_beam":
        state.update(_rfem_fixture())
    elif case.id == "software_read_does_not_require_write_approval":
        state.update(_software_fixture(action="read"))
    elif case.id == "dynamic_provider_tool_hidden_without_metadata":
        state["capabilityRegistry"] = CapabilityRegistry(
            capabilities=[_system_status_capability()]
        )
        state["toolRuntimeState"] = ToolRuntimeState(
            revision=12,
            providers=[
                ProviderRuntime(providerId="opendesign-system", status="running"),
                ProviderRuntime(providerId="dynamic-provider", status="running"),
            ],
            tools=[
                _system_status_runtime_tool(),
                ToolRuntime(
                    toolName="dynamic_unknown_tool",
                    capabilityId="missing_dynamic_capability",
                    providerId="dynamic-provider",
                    action="read",
                    risks=["read"],
                    enabled=True,
                    execution="mcp",
                ),
            ],
        )
    return state


def _software_fixture(action: str) -> dict[str, Any]:
    tool_name = f"structural_{action}"
    item = ToolInventoryItem(
        name=tool_name,
        capabilityId="structural_modeling",
        providerId="generic-structural-provider",
        action=action,
        risks=["read"] if action == "read" else ["read", "write"],
        execution="mcp",
        schemaKnownAtStartup=True,
        handler=None,
    )
    return {
        "capabilityRegistry": CapabilityRegistry(
            capabilities=[
                Capability(
                    capabilityId="structural_modeling",
                    providerId="generic-structural-provider",
                    domain="engineering_software",
                    resourceType="desktop_software",
                    actions=["read", "create", "update"],
                    risks=["read", "write"],
                    execution="mcp",
                    profiles={"software": "generic"},
                )
            ]
        ),
        "toolRuntimeState": ToolRuntimeState(
            revision=21,
            providers=[
                ProviderRuntime(
                    providerId="generic-structural-provider",
                    status="running",
                )
            ],
            tools=[
                ToolRuntime(
                    toolName=tool_name,
                    capabilityId="structural_modeling",
                    providerId="generic-structural-provider",
                    action=action,
                    risks=["read"] if action == "read" else ["read", "write"],
                    enabled=True,
                    execution="mcp",
                )
            ],
        ),
        "inventory": ToolInventory(items=[item]),
        "executor": FakeExecutor(),
    }


def _rfem_fixture() -> dict[str, Any]:
    provider_id = "dlubal-rfem-mcp_server"
    capability_id = "rfem_modeling"
    tools = [
        ("dlubal_rfem_create_model", "create", ["write"]),
        ("dlubal_rfem_create_object_list", "create", ["write", "external_effect"]),
        ("dlubal_rfem_get_object", "read", ["read"]),
    ]
    return {
        "capabilityRegistry": CapabilityRegistry(
            capabilities=[
                Capability(
                    capabilityId=capability_id,
                    providerId=provider_id,
                    domain="engineering_software",
                    resourceType="desktop_software",
                    actions=["read", "create"],
                    risks=["read", "write", "external_effect"],
                    execution="mcp",
                    profiles={"software": "rfem"},
                )
            ]
        ),
        "toolRuntimeState": ToolRuntimeState(
            revision=31,
            providers=[ProviderRuntime(providerId=provider_id, status="running")],
            tools=[
                ToolRuntime(
                    toolName=name,
                    capabilityId=capability_id,
                    providerId=provider_id,
                    action=action,
                    risks=risks,
                    enabled=True,
                    execution="mcp",
                )
                for name, action, risks in tools
            ],
        ),
        "inventory": ToolInventory(
            items=[
                ToolInventoryItem(
                    name=name,
                    capabilityId=capability_id,
                    providerId=provider_id,
                    action=action,
                    risks=risks,
                    execution="mcp",
                    schemaKnownAtStartup=True,
                    handler=None,
                )
                for name, action, risks in tools
            ]
        ),
        "executor": FakeExecutor(),
    }


def _system_web_capabilities() -> CapabilityRegistry:
    return CapabilityRegistry(
        capabilities=[
            _system_status_capability(),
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


def _system_status_capability() -> Capability:
    return Capability(
        capabilityId="system_status",
        providerId="opendesign-system",
        domain="system",
        resourceType="runtime_status",
        actions=["read"],
        risks=["read"],
        execution="server",
    )


def _system_web_runtime(
    *,
    web_enabled: bool = True,
    system_status: str = "running",
) -> ToolRuntimeState:
    return ToolRuntimeState(
        revision=3,
        providers=[
            ProviderRuntime(providerId="opendesign-system", status=system_status),
        ],
        tools=[
            _system_status_runtime_tool(),
            ToolRuntime(
                toolName="web_search",
                capabilityId="web_search",
                providerId="opendesign-system",
                action="search",
                risks=["external_effect"],
                enabled=web_enabled,
                execution="server",
            ),
        ],
    )


def _system_status_runtime_tool() -> ToolRuntime:
    return ToolRuntime(
        toolName="read_system_status",
        capabilityId="system_status",
        providerId="opendesign-system",
        action="read",
        risks=["read"],
        enabled=True,
        execution="server",
    )
