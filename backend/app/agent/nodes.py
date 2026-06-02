from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from langchain_core.messages import SystemMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.runtime import Runtime

from app.agent.context import (
    compact_messages_for_model,
    context_policy_from_settings,
    is_context_length_error,
    reactive_compact_messages,
)
from app.agent.prompts import SYSTEM_PROMPT
from app.agent.runtime.memory import load_long_term_memory, save_long_term_memory
from app.agent.runtime.modeling import (
    ainvoke_with_retry,
    bind_tools,
    build_model,
    candidate_model_names,
)
from app.agent.state import AgentState
from app.agent.tools.capabilities import select_tools_for_state
from app.agent.tools.mcp import load_mcp_tools
from app.agent.tools.policy import is_rfem_tool
from app.agent.tools.skills import LOAD_SKILL_TOOL_NAME, skill_catalog_from_tools
from app.agent.tools.todos import TODO_WRITE_TOOL_NAME
from app.runtime.config import AppSettings
from app.runtime.model_factory import select_relevant_tools_for_messages

TODO_REMINDER_THRESHOLD = 3


def _int_or_zero(value: Any) -> int:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0


def next_todo_round_count(state: AgentState | dict[str, Any]) -> int:
    current = _int_or_zero(state.get("todo_rounds_since_update", 0))
    messages = state.get("messages", [])
    if not messages:
        return current

    last_message = messages[-1]
    if not isinstance(last_message, ToolMessage):
        return current
    if last_message.name == TODO_WRITE_TOOL_NAME:
        return 0
    return current + 1


def build_system_messages(
    state: AgentState | dict[str, Any],
    *,
    memory_context: str,
    skill_catalog: str = "",
) -> list[SystemMessage]:
    messages = [SystemMessage(content=SYSTEM_PROMPT)]
    if skill_catalog:
        messages.append(
            SystemMessage(
                content=(
                    "可用技能目录（仅摘要，不包含完整技能正文）:\n"
                    f"{skill_catalog}\n"
                    f"当任务需要某项技能的完整说明时，先调用 {LOAD_SKILL_TOOL_NAME}(name) "
                    "按精确名称加载对应 SKILL.md；不要臆造未加载技能中的细节。"
                )
            )
        )
    if bool(state.get("web_search_enabled", False)):
        messages.append(
            SystemMessage(
                content=(
                    "联网搜索已开启。若用户询问当前、今天、实时、天气、新闻、价格、"
                    "官网资料、来源或引用，必须先调用联网搜索工具获取最新信息，"
                    "再基于工具返回结果回答；不要在未调用工具时声称无法联网。"
                )
            )
        )
    if _int_or_zero(state.get("todo_rounds_since_update", 0)) >= TODO_REMINDER_THRESHOLD:
        messages.append(
            SystemMessage(
                content=(
                    "Reminder: update your todo_write task list before continuing. "
                    "Keep exactly one item in_progress when work is underway, and mark "
                    "completed items promptly."
                )
            )
        )
    context_summary = str(state.get("context_summary") or "").strip()
    if context_summary:
        messages.append(SystemMessage(content=f"已压缩上下文摘要:\n{context_summary}"))
    if memory_context:
        messages.append(SystemMessage(content=f"长期记忆:\n{memory_context}"))
    return messages


def build_call_model_node(
    tools: Sequence[BaseTool],
    settings: AppSettings,
):
    all_tools = list(tools)
    skill_catalog = skill_catalog_from_tools(tuple(all_tools))
    context_policy = context_policy_from_settings(settings)

    async def call_model(
        state: AgentState,
        runtime: Runtime[Any],
    ) -> dict[str, Any]:
        state_messages = state.get("messages", [])
        compacted_state_messages = compact_messages_for_model(
            list(state_messages),
            context_policy,
        )
        todo_rounds_since_update = next_todo_round_count(state)
        candidate_tools = list(all_tools)
        if bool(state.get("rfem_mcp_enabled", False)) and not any(
            is_rfem_tool(tool) for tool in candidate_tools
        ):
            try:
                candidate_tools.extend(
                    await load_mcp_tools(settings, force_enabled_names={"rfem"})
                )
            except Exception:  # noqa: BLE001 - keep chat usable when RFEM is offline.
                candidate_tools = list(all_tools)

        web_tools = select_relevant_tools_for_messages(
            messages=state_messages,
            tools=candidate_tools,
        )
        relevant_tools = select_tools_for_state(
            state=dict(state),
            tools=candidate_tools,
            web_tools=web_tools,
        )
        memory_context = await load_long_term_memory(runtime)
        state_for_prompt = dict(state)
        state_for_prompt["todo_rounds_since_update"] = todo_rounds_since_update

        def build_model_input(messages: list[Any]) -> list[Any]:
            next_input = build_system_messages(
                state_for_prompt,
                memory_context=memory_context,
                skill_catalog=skill_catalog,
            )
            next_input.extend(messages)
            return next_input

        model_input = build_model_input(compacted_state_messages)

        last_error: Exception | None = None
        reactive_compactions = 0
        for model_name in candidate_model_names(compacted_state_messages, settings):
            runnable = bind_tools(build_model(model_name, settings), relevant_tools)
            while True:
                try:
                    response = await ainvoke_with_retry(runnable, model_input, settings)
                    await save_long_term_memory(
                        runtime,
                        messages=state_messages,
                        response=response,
                    )
                    return {
                        "messages": [response],
                        "todo_rounds_since_update": todo_rounds_since_update,
                    }
                except Exception as exc:  # noqa: BLE001 - try configured fallback models.
                    if (
                        is_context_length_error(exc)
                        and reactive_compactions < context_policy.max_reactive_compactions
                    ):
                        compacted_state_messages = reactive_compact_messages(
                            compacted_state_messages,
                            context_policy,
                        )
                        model_input = build_model_input(compacted_state_messages)
                        reactive_compactions += 1
                        continue
                    last_error = exc
                    break

        if last_error is None:
            raise RuntimeError("没有可用模型")
        raise last_error

    return call_model
