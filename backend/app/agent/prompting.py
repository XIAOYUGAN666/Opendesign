from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from langchain_core.messages import SystemMessage

TODO_REMINDER_THRESHOLD = 3
DEEP_AGENT_TODO_TOOL_NAME = "write_todos"


@dataclass(frozen=True, slots=True)
class PromptAssemblyContext:
    state: Mapping[str, Any]
    memory_context: str = ""
    skill_catalog: str = ""
    enabled_tool_names: Sequence[str] = ()


@dataclass(frozen=True, slots=True)
class PromptAssemblyResult:
    messages: list[SystemMessage]
    section_names: tuple[str, ...]
    cache_key: str


@dataclass(frozen=True, slots=True)
class PromptSection:
    name: str
    content: str


BASE_PROMPT_SECTIONS: tuple[PromptSection, ...] = (
    PromptSection(
        name="identity",
        content=(
            "你是 OpenDesign 工程助手。"
            "优先给出清晰、可执行、面向工程实践的回答。"
        ),
    ),
    PromptSection(
        name="workflow",
        content=(
            "遇到多步骤实现、调试、重构或资料排查任务时，"
            "使用 Deep Agents 内建 TodoList 维护当前 thread 的执行计划，"
            "并通过 stream.values.todos 对外暴露最新状态。"
            "遇到复杂资料排查、跨工具调查或可独立完成的子任务时，"
            "优先委派给官方 Deep Agents subagents；父流程只接收结论，"
            "不要把简单问答也委派出去。"
            "需要读取附件时使用 Deep Agents filesystem /attachments 路径。"
            "涉及 RFEM 模型写入、删除、覆盖或其他高风险 MCP 调用时，"
            "遵循官方 HITL interrupt/resume 流程，等待用户批准后再继续。"
        ),
    ),
    PromptSection(
        name="tool_policy",
        content=(
            "只有在用户需要外部实时信息、检索资料或调用系统能力时，才使用可用工具。"
            "不要编造工具没有返回的来源。"
        ),
    ),
    PromptSection(
        name="domain_policy",
        content=(
            "当使用 Dlubal 知识库回答时，必须给出 PDF 文件名、页码或网页链接等来源。"
            "当 RFEM 工具需要用户确认时，等待用户批准后再继续，不要绕过确认。"
            "当用户询问当前模型时，按服务端 DEFAULT_MODEL 配置回答。"
        ),
    ),
)


def _int_or_zero(value: Any) -> int:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0


def build_prompt_cache_key(context: PromptAssemblyContext) -> str:
    payload = {
        "enabled_tool_names": list(context.enabled_tool_names),
        "memory_context": context.memory_context,
        "skill_catalog": context.skill_catalog,
        "state": dict(context.state),
    }
    encoded = json.dumps(
        payload,
        default=str,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def assemble_system_prompt(context: PromptAssemblyContext) -> PromptAssemblyResult:
    sections = list(BASE_PROMPT_SECTIONS)

    if context.enabled_tool_names:
        tool_names = "\n".join(f"- {name}" for name in context.enabled_tool_names)
        sections.append(
            PromptSection(
                name="tools",
                content=(
                    "当前可用工具:\n"
                    f"{tool_names}\n"
                    "只基于本轮实际绑定的工具做能力判断，不要假设未列出的工具可用。"
                ),
            )
        )
        if any(str(name).startswith("mcp__") for name in context.enabled_tool_names):
            sections.append(
                PromptSection(
                    name="mcp_tool_usage",
                    content=(
                        "MCP 工具在本系统中已经作为 LangChain 直接工具绑定，"
                        "名称格式为 mcp__连接器__工具名。需要调用 RFEM 或其他 MCP 能力时，"
                        "直接调用当前可用工具列表中的 canonical 名称，例如 "
                        "mcp__rfem__create_nodes。"
                    ),
                )
            )

    if context.skill_catalog:
        sections.append(
            PromptSection(
                name="skill_catalog",
                content=(
                    "可用技能目录（仅摘要，不包含完整技能正文）:\n"
                    f"{context.skill_catalog}\n"
                    "这些技能由 Deep Agents skills 参数加载。需要完整规则时，"
                    "按技能名引用对应 SKILL.md 内容；不要臆造未加载技能中的细节。"
                ),
            )
        )

    raw_mcp = context.state.get("mcp")
    skill_injections = []
    if isinstance(raw_mcp, Mapping):
        skill_injections = [
            item for item in raw_mcp.get("skill_injections") or [] if isinstance(item, Mapping)
        ]
    if skill_injections:
        lines = [
            f"- {item.get('name')}: injection={item.get('level')}"
            for item in skill_injections
        ]
        sections.append(
            PromptSection(
                name="mcp_skill_injections",
                content=(
                    "已启用 MCP 专用技能摘要：\n"
                    + "\n".join(lines)
                    + "\n当任务需要完整规则时，按精确技能名引用对应 Deep Agents skill。"
                ),
            )
        )

    if bool(context.state.get("web_search_enabled", False)):
        sections.append(
            PromptSection(
                name="web_search",
                content=(
                    "联网搜索已开启。若用户询问当前、今天、实时、天气、新闻、价格、"
                    "官网资料、来源或引用，必须先调用联网搜索工具获取最新信息，"
                    "再基于工具返回结果回答；不要在未调用工具时声称无法联网。"
                ),
            )
        )

    todo_rounds = _int_or_zero(context.state.get("todo_rounds_since_update", 0))
    if todo_rounds >= TODO_REMINDER_THRESHOLD:
        sections.append(
            PromptSection(
                name="todo_reminder",
                content=(
                    f"Reminder: update your Deep Agents {DEEP_AGENT_TODO_TOOL_NAME} "
                    "TodoList before continuing. "
                    "Keep exactly one item in_progress when work is underway, and mark "
                    "completed items promptly."
                ),
            )
        )

    context_summary = str(context.state.get("context_summary") or "").strip()
    if context_summary:
        sections.append(
            PromptSection(
                name="context_summary",
                content=f"已压缩上下文摘要:\n{context_summary}",
            )
        )

    if context.memory_context:
        sections.append(
            PromptSection(
                name="memory",
                content=f"长期记忆:\n{context.memory_context}",
            )
        )

    return PromptAssemblyResult(
        messages=[SystemMessage(content=section.content) for section in sections],
        section_names=tuple(section.name for section in sections),
        cache_key=build_prompt_cache_key(context),
    )
