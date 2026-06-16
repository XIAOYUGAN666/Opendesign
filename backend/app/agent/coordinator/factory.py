"""
协调器构建工厂模块。

负责将状态管理（Backends）、人类干预策略（HITL）、子代理（Subagents）、
中间件（Middleware）和工具组装成一个功能完整的 `opendesign-coordinator` 实例，
是整个主控 Agent 初始化的入口。
"""

from __future__ import annotations

from typing import Any

from deepagents import create_deep_agent

from app.agent.coordinator.backends import build_coordinator_backend
from app.agent.coordinator.context import OpenDesignRunContext
from app.agent.coordinator.hitl import (
    build_interrupt_policy,
    build_runtime_mcp_interrupt_policy,
    build_runtime_mcp_tool_policy,
)
from app.agent.coordinator.middleware import RunScopedMcpToolsMiddleware
from app.agent.coordinator.modeling import configurable_model
from app.agent.coordinator.prompts import COORDINATOR_SYSTEM_PROMPT
from app.agent.coordinator.state import OpenDesignCoordinatorState
from app.agent.coordinator.subagents import build_subagents
from app.agent.coordinator.tools import (
    CapabilityScopedToolsMiddleware,
    group_tools_for_coordinator,
)
from app.modules.attachments.store import AttachmentStore
from app.modules.connectors.service import mcp_runtime_service

COORDINATOR_NAME = "opendesign-coordinator"


def build_opendesign_coordinator(
    *,
    settings: Any,
    checkpointer: Any,
    store: Any,
    thread_id: str,
    base_tools: list,
):
    """
    构建并初始化 OpenDesign 核心协调器（Coordinator）。

    作为整个多智能体系统的装配车间，负责将底层存储后端、HITL 审批策略、
    各类专业子代理（如知识库、RFEM 工程代理）以及可配的模型中间件
    统一组装成一个符合 LangGraph 规范的 Agent 实例。
    """
    grouped = group_tools_for_coordinator(base_tools)
    backend = build_coordinator_backend(
        attachment_store=AttachmentStore(settings.attachment_db_path),
        attachment_storage_root=settings.attachment_storage_root,
        thread_id=thread_id,
    )
    all_high_risk_tools = [*grouped.high_risk_tools]
    runtime_mcp_policy = build_runtime_mcp_tool_policy(mcp_runtime_service())
    static_interrupt_policy = build_interrupt_policy(all_high_risk_tools)
    interrupt_on = {
        **static_interrupt_policy,
        **build_runtime_mcp_interrupt_policy(runtime_mcp_policy),
    }
    subagents = build_subagents(
        knowledge_tools=grouped.knowledge_tools,
        rfem_tools=grouped.rfem_tools,
        runtime_mcp_policy=runtime_mcp_policy,
        interrupt_on=interrupt_on,
    )
    return create_deep_agent(
        name=COORDINATOR_NAME,
        model=settings.default_model,
        system_prompt=COORDINATOR_SYSTEM_PROMPT,
        tools=grouped.coordinator_tools,
        subagents=subagents,
        skills=[str(settings.skills_dir)],
        memory=["/memories/preferences.md"],
        backend=backend,
        middleware=[
            configurable_model,
            CapabilityScopedToolsMiddleware(),
            RunScopedMcpToolsMiddleware(allowed_tool_names=()),
        ],
        interrupt_on=interrupt_on,
        state_schema=OpenDesignCoordinatorState,
        context_schema=OpenDesignRunContext,
        checkpointer=checkpointer,
        store=store,
    )


__all__ = [
    "COORDINATOR_NAME",
    "OpenDesignCoordinatorState",
    "OpenDesignRunContext",
    "build_opendesign_coordinator",
]
