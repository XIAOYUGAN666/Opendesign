from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from langchain_core.messages import SystemMessage

from app.agent.tools.skills import LOAD_SKILL_TOOL_NAME
from app.agent.tools.task_system import (
    TASK_CLAIM_TOOL_NAME,
    TASK_COMPLETE_TOOL_NAME,
    TASK_CREATE_TOOL_NAME,
)
from app.agent.tools.todos import TODO_WRITE_TOOL_NAME

TODO_REMINDER_THRESHOLD = 3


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
            f"先使用 {TODO_WRITE_TOOL_NAME} 维护当前 thread 的执行计划，"
            "并在推进过程中更新任务状态。"
            "遇到复杂资料排查、跨工具调查或可独立完成的子任务时，"
            "可以使用 task 委派给隔离上下文的子任务执行器；父流程只接收结论，"
            "不要把简单问答也委派出去。"
            "当 task 子任务明显耗时且可独立运行时，可以设置 run_in_background=true "
            "把它放到后台；后台任务启动后先继续处理当前可推进的工作，"
            "后续会通过后台任务通知返回结果。"
            "遇到跨会话保留、需要 owner 认领或存在 blocked_by 依赖的目标时，"
            "使用持久任务系统："
            f"{TASK_CREATE_TOOL_NAME} 创建任务，"
            f"{TASK_CLAIM_TOOL_NAME} 认领未阻塞任务，"
            f"{TASK_COMPLETE_TOOL_NAME} 完成任务并解锁下游。"
            f"{TODO_WRITE_TOOL_NAME} 不是任务数据库，task 委派也不是持久任务系统。"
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
                    f"当任务需要某项技能的完整说明时，先调用 {LOAD_SKILL_TOOL_NAME}(name) "
                    "按精确名称加载对应 SKILL.md；不要臆造未加载技能中的细节。"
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
                    + "\n当任务需要完整规则时，调用 load_skill 精确加载对应技能。"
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
                    f"Reminder: update your {TODO_WRITE_TOOL_NAME} task list before continuing. "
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

    background_notifications = [
        str(notification).strip()
        for notification in context.state.get("background_notifications", []) or []
        if str(notification).strip()
    ]
    if background_notifications:
        sections.append(
            PromptSection(
                name="background_notifications",
                content=(
                    "后台任务通知（这些是系统注入的内部事件，不是用户新请求）:\n"
                    + "\n\n".join(background_notifications)
                ),
            )
        )

    team_notifications = [
        str(notification).strip()
        for notification in context.state.get("team_notifications", []) or []
        if str(notification).strip()
    ]
    if team_notifications:
        sections.append(
            PromptSection(
                name="team_notifications",
                content=(
                    "队友消息（这些是系统注入的团队收件箱事件，不是用户新请求）:\n"
                    + "\n\n".join(team_notifications)
                ),
            )
        )

    team_protocols = [
        protocol
        for protocol in context.state.get("team_protocols", []) or []
        if isinstance(protocol, Mapping)
    ]
    if team_protocols:
        sections.append(
            PromptSection(
                name="team_protocols",
                content=(
                    "团队协议状态（request_id 用于关联队友请求与响应；"
                    "pending 表示等待响应，approved/rejected 表示已处理）:\n"
                    + json.dumps(
                        team_protocols[-10:],
                        ensure_ascii=False,
                        default=str,
                        indent=2,
                    )
                ),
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
