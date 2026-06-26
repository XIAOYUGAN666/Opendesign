from __future__ import annotations

import asyncio
import json

import pytest

from app.agent.capabilities.models import Capability, CapabilityRegistry
from app.agent.policy.models import (
    ApprovalPolicy,
    FailurePolicy,
    HarnessPolicy,
    RoutePolicy,
    ToolBudget,
)
from app.agent.tools.executor import GovernedToolExecutor
from app.agent.tools.inventory import ToolInventory
from app.agent.tools.metadata import ToolMetadata
from app.agent.tools.runtime_state import ProviderRuntime, ToolRuntime, ToolRuntimeState
from app.agent.workflows.software_execute import software_execute_workflow
from app.agent.workflows.software_export import software_export_workflow
from app.agent.workflows.software_read import software_read_workflow
from app.agent.workflows.software_write import software_write_workflow


class RecordingHandler:
    def __init__(self, name: str, events: list[str]) -> None:
        self.name = name
        self.events = events
        self.active = 0
        self.max_active = 0

    async def invoke(self, arguments: dict[str, object]) -> dict[str, object]:
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        self.events.append(f"start:{self.name}")
        await asyncio.sleep(0)
        self.events.append(f"end:{self.name}")
        self.active -= 1
        return {"tool": self.name, "arguments": arguments}


def capabilities() -> CapabilityRegistry:
    return CapabilityRegistry(
        capabilities=[
            Capability(
                capabilityId="cad_modeling",
                providerId="fake-cad",
                domain="engineering_software",
                resourceType="desktop_software",
                actions=["read", "create", "update", "export"],
                risks=["read", "write"],
                execution="mcp",
                profiles={"software": "fake-cad"},
            ),
            Capability(
                capabilityId="analysis_modeling",
                providerId="fake-analysis",
                domain="engineering_software",
                resourceType="desktop_software",
                actions=["execute"],
                risks=["external_effect"],
                execution="mcp",
                profiles={"software": "fake-analysis"},
            ),
            Capability(
                capabilityId="rfem_modeling",
                providerId="dlubal-rfem-mcp_server",
                domain="engineering_software",
                resourceType="desktop_software",
                actions=["read", "create"],
                risks=["read", "write", "external_effect"],
                execution="mcp",
                profiles={"software": "rfem"},
            ),
        ]
    )


def runtime() -> ToolRuntimeState:
    return ToolRuntimeState(
        revision=7,
        providers=[
            ProviderRuntime(providerId="fake-cad", status="running"),
            ProviderRuntime(providerId="fake-analysis", status="running"),
            ProviderRuntime(providerId="dlubal-rfem-mcp_server", status="running"),
        ],
        tools=[
            ToolRuntime(
                toolName="fake_cad_read",
                capabilityId="cad_modeling",
                providerId="fake-cad",
                action="read",
                risks=["read"],
                enabled=True,
                execution="mcp",
            ),
            ToolRuntime(
                toolName="fake_cad_create",
                capabilityId="cad_modeling",
                providerId="fake-cad",
                action="create",
                risks=["write"],
                enabled=True,
                execution="mcp",
            ),
            ToolRuntime(
                toolName="fake_analysis_execute",
                capabilityId="analysis_modeling",
                providerId="fake-analysis",
                action="execute",
                risks=["external_effect"],
                enabled=True,
                execution="mcp",
            ),
            ToolRuntime(
                toolName="fake_cad_export",
                capabilityId="cad_modeling",
                providerId="fake-cad",
                action="export",
                risks=["read"],
                enabled=True,
                execution="mcp",
            ),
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
    )


def policy() -> HarnessPolicy:
    return HarnessPolicy(
        allowedDomains=["engineering_software"],
        allowedActions=["read", "create", "update", "execute", "export"],
        allowedRisks=["read", "write", "external_effect"],
        toolBudget=ToolBudget(maxToolCalls=5),
        failurePolicy=FailurePolicy(),
        approvalPolicy=ApprovalPolicy(requiresApproval=True),
        routePolicy=RoutePolicy(route="deterministic", workflow="software_write"),
    )


def inventory_and_executor() -> tuple[ToolInventory, GovernedToolExecutor, dict[str, RecordingHandler]]:
    events: list[str] = []
    handlers = {
        "fake_cad_read": RecordingHandler("fake_cad_read", events),
        "fake_cad_create": RecordingHandler("fake_cad_create", events),
        "fake_analysis_execute": RecordingHandler("fake_analysis_execute", events),
        "fake_cad_export": RecordingHandler("fake_cad_export", events),
        "dlubal_rfem_create_model": RecordingHandler("dlubal_rfem_create_model", events),
        "dlubal_rfem_create_object_list": RecordingHandler(
            "dlubal_rfem_create_object_list",
            events,
        ),
        "dlubal_rfem_get_object": RecordingHandler("dlubal_rfem_get_object", events),
    }
    inventory = ToolInventory.from_metadata(
        [
            ToolMetadata(
                name="fake_cad_read",
                capabilityId="cad_modeling",
                providerId="fake-cad",
                action="read",
                risks=["read"],
                execution="mcp",
            ),
            ToolMetadata(
                name="fake_cad_create",
                capabilityId="cad_modeling",
                providerId="fake-cad",
                action="create",
                risks=["write"],
                execution="mcp",
            ),
            ToolMetadata(
                name="fake_analysis_execute",
                capabilityId="analysis_modeling",
                providerId="fake-analysis",
                action="execute",
                risks=["external_effect"],
                execution="mcp",
            ),
            ToolMetadata(
                name="fake_cad_export",
                capabilityId="cad_modeling",
                providerId="fake-cad",
                action="export",
                risks=["read"],
                execution="mcp",
            ),
            ToolMetadata(
                name="dlubal_rfem_create_model",
                capabilityId="rfem_modeling",
                providerId="dlubal-rfem-mcp_server",
                action="create",
                risks=["write"],
                execution="mcp",
            ),
            ToolMetadata(
                name="dlubal_rfem_create_object_list",
                capabilityId="rfem_modeling",
                providerId="dlubal-rfem-mcp_server",
                action="create",
                risks=["write", "external_effect"],
                execution="mcp",
            ),
            ToolMetadata(
                name="dlubal_rfem_get_object",
                capabilityId="rfem_modeling",
                providerId="dlubal-rfem-mcp_server",
                action="read",
                risks=["read"],
                execution="mcp",
            ),
        ],
        handlers=handlers,
    )
    executor = GovernedToolExecutor(
        inventory=inventory,
        read_capabilities=capabilities,
        read_runtime=runtime,
        policy=policy(),
    )
    return inventory, executor, handlers


def state(*, approval: str | None = None) -> dict:
    inventory, executor, handlers = inventory_and_executor()
    return {
        "capabilityRegistry": capabilities(),
        "toolRuntimeState": runtime(),
        "inventory": inventory,
        "executor": executor,
        "policy": policy(),
        "softwareArguments": {"objectType": "member"},
        "approvalDecision": approval,
        "_handlers": handlers,
    }


@pytest.mark.asyncio
async def test_software_read_uses_provider_neutral_read_tool() -> None:
    result = await software_read_workflow(state())

    assert result["actionPlan"][0]["providerId"] == "fake-cad"
    assert result["actionPlan"][0]["action"] == "read"
    assert result["results"][0]["tool"] == "fake_cad_read"
    assert "rfem" not in json.dumps(result).lower()


@pytest.mark.asyncio
async def test_software_write_requires_approval_before_execution() -> None:
    result = await software_write_workflow(state())

    assert result["errorClass"] == "approval_required"
    assert result["approvalRequired"] is True
    assert result["results"] == []


@pytest.mark.asyncio
async def test_software_write_executes_approved_actions_sequentially() -> None:
    workflow_state = state(approval="approved")

    result = await software_write_workflow(workflow_state)

    assert result["errorClass"] is None
    assert result["actionPlan"][0]["action"] == "create"
    assert result["results"][0]["tool"] == "fake_cad_create"
    assert workflow_state["_handlers"]["fake_cad_create"].max_active == 1


@pytest.mark.asyncio
async def test_software_write_rfem_intent_does_not_use_mvp_business_workflow() -> None:
    workflow_state = state()
    workflow_state["normalizedIntent"] = {
        "operation": "create",
        "targetSystem": "rfem",
        "targetObject": "steel_i_beam",
        "parameters": {"lengthMeters": 1.0},
    }
    workflow_state["visibleToolNames"] = [
        "dlubal_rfem_create_model",
        "dlubal_rfem_create_object_list",
        "dlubal_rfem_get_object",
    ]

    result = await software_write_workflow(workflow_state)

    assert "candidateActions" not in result
    assert "selectedAction" not in result
    assert "preflightResult" not in result
    assert "policyDecision" not in result
    assert result["actionPlan"][0]["toolName"] == "dlubal_rfem_create_model"
    assert result["finalInterruptPolicy"]["allowedDecisions"] == [
        "approve",
        "edit",
        "reject",
        "respond",
    ]
    assert "工字钢梁" not in json.dumps(result, ensure_ascii=False)


@pytest.mark.asyncio
async def test_software_write_rfem_generic_approval_can_resume_without_mvp_payload() -> None:
    workflow_state = state()
    workflow_state["normalizedIntent"] = {
        "operation": "create",
        "targetSystem": "rfem",
        "targetObject": "steel_i_beam",
        "parameters": {"lengthMeters": 1.0},
    }
    workflow_state["visibleToolNames"] = [
        "dlubal_rfem_create_model",
        "dlubal_rfem_create_object_list",
        "dlubal_rfem_get_object",
    ]
    payloads: list[dict] = []

    def approve(payload: dict) -> dict:
        payloads.append(payload)
        return {
            "decisions": [{"type": "approve"}],
            "runtimeRevision": payload["runtimeRevision"],
        }

    result = await software_write_workflow(workflow_state, interrupt_func=approve)

    assert payloads
    payload = payloads[0]
    assert payload["toolName"] == "dlubal_rfem_create_model"
    assert payload["allowedDecisions"] == ["approve", "edit", "reject", "respond"]
    assert "argsSummary" not in payload
    assert "assumptions" not in payload
    assert "工字钢梁" not in json.dumps(payload, ensure_ascii=False)
    assert result["errorClass"] is None
    assert result["approvalRequired"] is False
    assert result["toolCallCounts"]["dlubal_rfem_create_model"] == 1
    assert workflow_state["_handlers"]["dlubal_rfem_create_model"].max_active == 1


@pytest.mark.asyncio
async def test_software_execute_and_export_use_matching_provider_actions() -> None:
    execute_result = await software_execute_workflow(state(approval="approved"))
    export_result = await software_export_workflow(state(approval="approved"))

    assert execute_result["actionPlan"][0]["providerId"] == "fake-analysis"
    assert execute_result["results"][0]["tool"] == "fake_analysis_execute"
    assert export_result["actionPlan"][0]["providerId"] == "fake-cad"
    assert export_result["results"][0]["tool"] == "fake_cad_export"
