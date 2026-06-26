from __future__ import annotations

import json

import pytest
from langchain.agents.middleware.types import ToolCallRequest
from langchain_core.messages import HumanMessage, ToolMessage

from app.agent.governance.graph import create_governance_graph
from app.agent.governance.trace import build_trace_contract
from app.agent.middleware.observability import GovernanceObservabilityMiddleware
from app.agent.policy.resolver import load_builtin_harness_policy, resolve_policy


def test_trace_contract_contains_stable_index_fields_and_reasons() -> None:
    policy = resolve_policy("status_query", load_builtin_harness_policy())

    trace = build_trace_contract(
        {
            "runtimeContext": {
                "threadId": "thread-1",
                "currentDate": "2026-06-24",
            },
            "runId": "run-1",
            "taskClass": "status_query",
            "classificationReason": "rule: clear status query",
            "requiredCapabilities": [],
            "policy": policy,
            "route": "provider_status",
            "workflowProfile": "provider_status",
            "workflowSelectionReason": "exact task class workflow",
            "visibleToolNames": ["read_system_status"],
            "hiddenToolsWithReasons": [
                {"tool_name": "web_search", "reason": "domain not allowed"}
            ],
            "toolCallCounts": {},
            "toolEvents": [],
            "errorClass": None,
            "providerRuntimeRevision": 3,
        }
    )

    assert trace["task_class"] == "status_query"
    assert trace["route"] == "deterministic"
    assert trace["workflow_profile"] == "provider_status"
    assert trace["policy_id"] == "harness:status_query"
    assert trace["policy_version"] == 1
    assert trace["provider_runtime_revision"] == 3
    assert trace["classification_reason"] == "rule: clear status query"
    assert trace["capability_resolution_reason"]
    assert trace["workflow_selection_reason"] == "exact task class workflow"
    json.dumps(trace)


def test_trace_includes_rfem_governed_workflow_fields() -> None:
    trace = build_trace_contract(
        {
            "normalizedIntent": {"operation": "create", "targetSystem": "rfem"},
            "candidateActions": [{"id": "rfem-create-1m-steel-i-beam"}],
            "selectedAction": {"id": "rfem-create-1m-steel-i-beam"},
            "preflightResult": {"status": "pass"},
            "policyDecision": {"status": "allow", "decisionSource": "full_access"},
            "finalResponse": "done",
        }
    )

    assert trace["normalized_intent"]["targetSystem"] == "rfem"
    assert trace["selected_action"]["id"] == "rfem-create-1m-steel-i-beam"
    assert trace["preflight_result"]["status"] == "pass"
    assert trace["policy_decision"]["status"] == "allow"
    assert trace["final_response_present"] is True


@pytest.mark.asyncio
async def test_governance_graph_finalizes_trace_contract() -> None:
    graph = create_governance_graph(deep_agent=None)

    result = await graph.ainvoke(
        {"messages": [HumanMessage(content="当前有哪些能力可用")]},
        context={"modelName": "dynamic", "currentDate": "2026-06-24"},
    )

    trace = result["trace"]
    assert trace["task_class"] == "status_query"
    assert trace["route"] == "deterministic"
    assert trace["workflow_profile"] == "provider_status"
    assert "visible_tools" in trace
    assert "tool_events" in trace


def test_governance_observability_middleware_records_tool_events() -> None:
    middleware = GovernanceObservabilityMiddleware()
    request = ToolCallRequest(
        tool_call={"id": "call-1", "name": "web_search", "args": {}},
        tool=None,
        state={
            "toolMetadataByName": {
                "web_search": {
                    "capability_id": "web_search",
                    "provider_id": "opendesign-system",
                    "action": "read",
                    "risks": ["read"],
                }
            }
        },
        runtime=None,
    )

    result = middleware.wrap_tool_call(
        request,
        lambda next_request: ToolMessage(
            content="ok",
            tool_call_id=next_request.tool_call["id"],
            name=next_request.tool_call["name"],
            status="success",
        ),
    )

    assert result.status == "success"
    assert request.state["toolEvents"] == [
        {
            "tool_name": "web_search",
            "capability_id": "web_search",
            "provider_id": "opendesign-system",
            "action": "read",
            "risks": ["read"],
            "outcome": "success",
            "reason": "",
            "error_class": None,
        }
    ]
