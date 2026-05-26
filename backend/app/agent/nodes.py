from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from langchain_core.messages import AnyMessage, SystemMessage
from langchain_core.tools import BaseTool
from langgraph.runtime import Runtime

from app.agent.capabilities import select_tools_for_state
from app.agent.mcp import load_mcp_tools
from app.agent.memory import load_long_term_memory, save_long_term_memory
from app.agent.modeling import ainvoke_with_retry, bind_tools, build_model, candidate_model_names
from app.agent.prompts import SYSTEM_PROMPT
from app.agent.state import AgentState
from app.agent.tool_policy import is_rfem_tool
from app.runtime.config import AppSettings
from app.runtime.model_factory import select_relevant_tools_for_messages


def build_call_model_node(
    tools: Sequence[BaseTool],
    settings: AppSettings,
):
    all_tools = list(tools)

    async def call_model(
        state: AgentState,
        runtime: Runtime[Any],
    ) -> dict[str, list[AnyMessage]]:
        state_messages = state.get("messages", [])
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
        model_input = [SystemMessage(content=SYSTEM_PROMPT)]
        memory_context = await load_long_term_memory(runtime)
        if memory_context:
            model_input.append(SystemMessage(content=f"长期记忆:\n{memory_context}"))
        model_input.extend(state_messages)

        last_error: Exception | None = None
        for model_name in candidate_model_names(state_messages, settings):
            try:
                runnable = bind_tools(build_model(model_name, settings), relevant_tools)
                response = await ainvoke_with_retry(runnable, model_input, settings)
                await save_long_term_memory(
                    runtime,
                    messages=state_messages,
                    response=response,
                )
                return {"messages": [response]}
            except Exception as exc:  # noqa: BLE001 - try configured fallback models.
                last_error = exc
                continue

        if last_error is None:
            raise RuntimeError("没有可用模型")
        raise last_error

    return call_model
