from __future__ import annotations

from collections.abc import Sequence

from langchain_core.tools import BaseTool

from app.agent.coordinator.hitl import (
    RuntimeMcpToolPolicy,
    build_runtime_mcp_interrupt_policy,
)
from app.agent.coordinator.middleware import RunScopedMcpToolsMiddleware
from app.agent.coordinator.tools import CapabilityScopedToolsMiddleware
from app.modules.knowledge.agent.subagent import build_knowledge_subagent


def build_subagents(
    *,
    knowledge_tools: Sequence[BaseTool],
    rfem_tools: Sequence[BaseTool],
    runtime_mcp_policy: RuntimeMcpToolPolicy | None = None,
    interrupt_on: dict[str, dict[str, list[str]]] | None = None,
) -> list[dict]:
    runtime_policy = runtime_mcp_policy or RuntimeMcpToolPolicy(
        known_tool_names=frozenset(),
        read_only_tool_names=frozenset(),
        high_risk_tool_names=frozenset(),
    )
    subagent_interrupt_policy = {
        **(interrupt_on or {}),
        **build_runtime_mcp_interrupt_policy(runtime_policy),
    }
    knowledge_middleware = [
        CapabilityScopedToolsMiddleware(),
        RunScopedMcpToolsMiddleware(allowed_tool_names=()),
    ]
    return [
        build_knowledge_subagent(
            knowledge_tools=knowledge_tools,
            interrupt_on=subagent_interrupt_policy,
            middleware=knowledge_middleware,
        ),
        {
            "name": "rfem-engineer",
            "description": "读取、分析和必要时修改 RFEM 模型；写操作必须经过 HITL。",
            "system_prompt": (
                "你是 RFEM 工程子代理。任何会修改模型、提交计算、保存、覆盖或导出的动作，"
                "必须通过工具审批流执行。先解释目标对象、风险级别和预期影响。"
            ),
            "tools": list(rfem_tools),
            "middleware": [
                CapabilityScopedToolsMiddleware(),
                RunScopedMcpToolsMiddleware(allowed_tool_names=runtime_policy.known_tool_names),
            ],
            "interrupt_on": subagent_interrupt_policy,
        },
        {
            "name": "attachment-analyst",
            "description": "读取附件、摘要附件、提取结构化信息并说明引用路径。",
            "system_prompt": (
                "你是附件分析子代理。使用 Deep Agents 内建 filesystem 工具读取 "
                "/attachments/ 虚拟路径，先 ls /attachments/，再 read_file 需要的 "
                "metadata.json、extracted.txt 或原始文件；避免暴露真实存储路径。"
            ),
            "tools": [],
            "middleware": [
                CapabilityScopedToolsMiddleware(),
                RunScopedMcpToolsMiddleware(allowed_tool_names=()),
            ],
            "interrupt_on": subagent_interrupt_policy,
        },
    ]
