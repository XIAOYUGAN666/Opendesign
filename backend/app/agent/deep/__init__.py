from __future__ import annotations

from typing import Any

from deepagents import create_deep_agent

from app.agent.deep.backends import build_deep_agent_backend
from app.agent.deep.context import OpenDesignRunContext
from app.agent.deep.hitl import build_interrupt_policy
from app.agent.deep.mcp import RunScopedMcpToolsMiddleware
from app.agent.deep.modeling import configurable_model
from app.agent.deep.state import OpenDesignDeepAgentState
from app.agent.deep.subagents import build_subagents
from app.agent.deep.tools import CapabilityScopedToolsMiddleware, group_tools_for_deep_agent
from app.agent.runtime.modeling import build_model
from app.attachments.store import AttachmentStore


def build_opendesign_deep_agent(
    *,
    settings: Any,
    checkpointer: Any,
    store: Any,
    thread_id: str,
    base_tools: list,
):
    grouped = group_tools_for_deep_agent(base_tools)
    backend = build_deep_agent_backend(
        attachment_store=AttachmentStore(settings.attachment_db_path),
        attachment_storage_root=settings.attachment_storage_root,
        thread_id=thread_id,
    )
    all_high_risk_tools = [*grouped.high_risk_tools]
    subagents = build_subagents(
        knowledge_tools=grouped.knowledge_tools,
        rfem_tools=grouped.rfem_tools,
        attachment_tools=grouped.attachment_tools,
    )
    return create_deep_agent(
        name="opendesign-coordinator",
        model=build_model(settings.default_model, settings),
        system_prompt=(
            "你是 OpenDesign Coordinator。你使用 Deep Agents 内建 todo、filesystem、skills、"
            "subagents 和 HITL。优先把知识检索、RFEM 工程和附件分析委派给对应 subagent。"
        ),
        tools=grouped.coordinator_tools,
        subagents=subagents,
        skills=[str(settings.skills_dir)],
        memory=["/memories/preferences.md"],
        backend=backend,
        middleware=[
            configurable_model,
            CapabilityScopedToolsMiddleware(),
            RunScopedMcpToolsMiddleware(),
        ],
        interrupt_on=build_interrupt_policy(all_high_risk_tools),
        state_schema=OpenDesignDeepAgentState,
        context_schema=OpenDesignRunContext,
        checkpointer=checkpointer,
        store=store,
    )


__all__ = [
    "OpenDesignDeepAgentState",
    "OpenDesignRunContext",
    "build_opendesign_deep_agent",
]
