from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from uuid import UUID

from langchain_core.messages import ToolMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import StructuredTool
from langgraph.prebuilt.tool_node import ToolCallRequest

from app.agent.tools.hooks import ToolHookRegistry
from app.agent.tools.policy import (
    PermissionPolicy,
    ToolPolicy,
    classify_tool_risk,
    is_rfem_tool,
)
from app.knowledge.store import KnowledgeAdminStore


def test_tool_policy_classifies_read_tools_as_low_risk():
    tool = StructuredTool.from_function(
        func=lambda object_id: f"object {object_id}",
        name="rfem_get_member",
        description="Read RFEM member data",
    )

    policy = classify_tool_risk(tool)

    assert is_rfem_tool(tool)
    assert policy.risk_level == "read"
    assert policy.requires_confirmation is False


def test_tool_policy_classifies_model_changes_as_high_risk():
    tool = StructuredTool.from_function(
        func=lambda member_id, force: "load applied",
        name="rfem_create_member_load",
        description="Create or modify loads in RFEM",
    )

    policy = classify_tool_risk(tool)

    assert policy.risk_level == "high"
    assert policy.requires_confirmation is True


def _high_risk_rfem_policy(tool_name: str) -> ToolPolicy:
    return ToolPolicy(
        server="rfem",
        tool_name=tool_name,
        risk_level="high",
        requires_confirmation=True,
    )


def _descriptor(policy: ToolPolicy):
    return SimpleNamespace(
        name=policy.tool_name,
        group=policy.server,
        risk_level=policy.risk_level,
        requires_confirmation=policy.requires_confirmation,
    )


def _request(
    tool_name: str,
    args: dict,
    config: RunnableConfig | None = None,
) -> ToolCallRequest:
    return ToolCallRequest(
        tool_call={"name": tool_name, "args": args, "id": "tool-call-1"},
        tool=None,
        state={"rfem_mcp_enabled": True},
        runtime=SimpleNamespace(config=config or {}, context={}, store=None),
    )


async def _execute(request: ToolCallRequest) -> ToolMessage:
    return ToolMessage(
        content=f"created {request.tool_call['args']}",
        name=request.tool_call["name"],
        tool_call_id=request.tool_call["id"],
    )


def test_permission_policy_approves_high_risk_tool_and_audits_decision(
    monkeypatch,
    tmp_path,
):
    store = KnowledgeAdminStore(tmp_path / "admin.db")
    calls: list[int] = []
    policy = _high_risk_rfem_policy("rfem_create_member")
    registry = ToolHookRegistry(
        descriptors_by_name={policy.tool_name: _descriptor(policy)}
    )
    registry.register_pre_tool_use(
        PermissionPolicy(audit_store_factory=lambda: store).pre_tool_use
    )
    monkeypatch.setattr(
        "app.agent.tools.policy.interrupt",
        lambda payload: {"type": "approve"},
    )

    async def execute(request: ToolCallRequest) -> ToolMessage:
        calls.append(request.tool_call["args"]["member_id"])
        return await _execute(request)

    result = asyncio.run(
        registry.awrap_tool_call(
            _request(policy.tool_name, {"member_id": 42}),
            execute,
        )
    )

    assert result.content == "created {'member_id': 42}"
    assert calls == [42]
    audit_log = store.list_tool_audit_logs()[0]
    assert audit_log["server"] == "rfem"
    assert audit_log["tool_name"] == "rfem_create_member"
    assert audit_log["decision"] == "approve"
    assert json.loads(audit_log["args_json"]) == {"member_id": 42}
    assert audit_log["thread_id"] is None
    assert audit_log["run_id"] is None


def test_permission_policy_audits_thread_and_run_ids_from_runnable_config(
    monkeypatch,
    tmp_path,
):
    store = KnowledgeAdminStore(tmp_path / "admin.db")
    policy = _high_risk_rfem_policy("rfem_create_member")
    registry = ToolHookRegistry(
        descriptors_by_name={policy.tool_name: _descriptor(policy)}
    )
    registry.register_pre_tool_use(
        PermissionPolicy(audit_store_factory=lambda: store).pre_tool_use
    )
    monkeypatch.setattr(
        "app.agent.tools.policy.interrupt",
        lambda payload: {"type": "approve"},
    )

    config: RunnableConfig = {
        "configurable": {"thread_id": "thread-a"},
        "metadata": {"run_id": "agent-run-123"},
        "run_id": UUID("00000000-0000-0000-0000-000000000123"),
    }

    result = asyncio.run(
        registry.awrap_tool_call(
            _request(policy.tool_name, {"member_id": 42}, config),
            _execute,
        )
    )

    assert result.content == "created {'member_id': 42}"
    audit_log = store.list_tool_audit_logs()[0]
    assert audit_log["thread_id"] == "thread-a"
    assert audit_log["run_id"] == "agent-run-123"


def test_permission_policy_rejects_high_risk_tool_and_audits_without_execution(
    monkeypatch,
    tmp_path,
):
    store = KnowledgeAdminStore(tmp_path / "admin.db")
    calls: list[int] = []
    policy = _high_risk_rfem_policy("rfem_create_member")
    registry = ToolHookRegistry(
        descriptors_by_name={policy.tool_name: _descriptor(policy)}
    )
    registry.register_pre_tool_use(
        PermissionPolicy(audit_store_factory=lambda: store).pre_tool_use
    )
    monkeypatch.setattr(
        "app.agent.tools.policy.interrupt",
        lambda payload: {"type": "reject", "message": "too risky"},
    )

    async def execute(request: ToolCallRequest) -> ToolMessage:
        calls.append(request.tool_call["args"]["member_id"])
        return await _execute(request)

    result = asyncio.run(
        registry.awrap_tool_call(
            _request(policy.tool_name, {"member_id": 7}),
            execute,
        )
    )

    assert "用户已拒绝执行 RFEM 工具调用" in result.content
    assert calls == []
    audit_log = store.list_tool_audit_logs()[0]
    assert audit_log["decision"] == "reject"
    assert json.loads(audit_log["args_json"]) == {"member_id": 7}


def test_permission_policy_edits_high_risk_tool_args_and_audits_edited_args(
    monkeypatch,
    tmp_path,
):
    store = KnowledgeAdminStore(tmp_path / "admin.db")
    calls: list[dict[str, float | int]] = []
    policy = _high_risk_rfem_policy("rfem_create_member_load")
    registry = ToolHookRegistry(
        descriptors_by_name={policy.tool_name: _descriptor(policy)}
    )
    registry.register_pre_tool_use(
        PermissionPolicy(audit_store_factory=lambda: store).pre_tool_use
    )
    monkeypatch.setattr(
        "app.agent.tools.policy.interrupt",
        lambda payload: {
            "decision": "edit",
            "args": {"member_id": 8, "force": 12.5},
        },
    )

    async def execute(request: ToolCallRequest) -> ToolMessage:
        calls.append(request.tool_call["args"])
        return await _execute(request)

    result = asyncio.run(
        registry.awrap_tool_call(
            _request(policy.tool_name, {"member_id": 7, "force": 9.0}),
            execute,
        )
    )

    assert result.content == "created {'member_id': 8, 'force': 12.5}"
    assert calls == [{"member_id": 8, "force": 12.5}]
    audit_log = store.list_tool_audit_logs()[0]
    assert audit_log["decision"] == "edit"
    assert json.loads(audit_log["args_json"]) == {"member_id": 8, "force": 12.5}
