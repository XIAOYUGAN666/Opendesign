from __future__ import annotations

from collections.abc import Sequence
from typing import Annotated, Any

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool, StructuredTool
from langgraph.prebuilt import InjectedState, ToolNode

from app.agent.messages import message_text
from app.agent.runtime.modeling import ainvoke_with_retry, bind_tools, build_model
from app.agent.tools.compact import COMPACT_TOOL_NAME
from app.agent.tools.mcp import MCP_CONNECT_TOOL_NAME, MCP_LIST_SERVERS_TOOL_NAME
from app.agent.tools.skills import LOAD_SKILL_TOOL_NAME
from app.agent.tools.task_system import TASK_SYSTEM_TOOL_NAMES
from app.agent.tools.team import TEAM_TOOL_NAMES
from app.agent.tools.todos import TODO_WRITE_TOOL_NAME
from app.agent.tools.worktrees import WORKTREE_TOOL_NAMES
from app.runtime.config import AppSettings

TASK_TOOL_NAME = "task"
DEFAULT_SUBTASK_MAX_TURNS = 8

SUBTASK_SYSTEM_PROMPT = (
    "You are a focused OpenDesign subtask agent. Work only on the delegated task. "
    "Use the available read-only tools when needed, then return a concise final summary. "
    "Do not delegate further and do not update the parent plan."
)


def _descriptor_attr(descriptor: Any, name: str, default: Any = None) -> Any:
    if isinstance(descriptor, dict):
        return descriptor.get(name, default)
    return getattr(descriptor, name, default)


def _tool_name(tool: Any) -> str:
    return str(getattr(tool, "name", "") or "")


def allowed_subtask_descriptors(
    descriptors: Sequence[Any],
    *,
    state: dict[str, Any],
    intent_tools: Sequence[BaseTool] = (),
) -> list[Any]:
    """Return enabled read-only tools a child task may use."""

    intent_tool_ids = {id(tool) for tool in intent_tools}
    allowed: list[Any] = []
    for descriptor in descriptors:
        name = str(_descriptor_attr(descriptor, "name", "") or "")
        if name in {
            TASK_TOOL_NAME,
            TODO_WRITE_TOOL_NAME,
            LOAD_SKILL_TOOL_NAME,
            COMPACT_TOOL_NAME,
            MCP_CONNECT_TOOL_NAME,
            MCP_LIST_SERVERS_TOOL_NAME,
            *TEAM_TOOL_NAMES,
            *TASK_SYSTEM_TOOL_NAMES,
            *WORKTREE_TOOL_NAMES,
        }:
            continue
        if not bool(_descriptor_attr(descriptor, "read_only", False)):
            continue
        if bool(_descriptor_attr(descriptor, "requires_confirmation", False)):
            continue

        is_enabled_for_state = getattr(descriptor, "is_enabled_for_state", None)
        if callable(is_enabled_for_state):
            if not is_enabled_for_state(state):
                continue
        elif _descriptor_attr(descriptor, "requires_flag") is not None:
            if not bool(state.get(str(_descriptor_attr(descriptor, "requires_flag")))):
                continue
        elif not bool(_descriptor_attr(descriptor, "enabled_by_default", False)):
            continue

        tool = _descriptor_attr(descriptor, "tool")
        if _descriptor_attr(descriptor, "source") == "web" and id(tool) not in intent_tool_ids:
            continue
        allowed.append(descriptor)
    return allowed


class TaskExecutor:
    def __init__(
        self,
        *,
        tool_descriptors: Sequence[Any],
        model: Any | None = None,
        settings: AppSettings | None = None,
        tool_hooks: Any | None = None,
        max_turns: int = DEFAULT_SUBTASK_MAX_TURNS,
    ) -> None:
        self.tool_descriptors = list(tool_descriptors)
        self.model = model
        self.settings = settings
        self.tool_hooks = tool_hooks
        self.max_turns = max(1, int(max_turns))

    async def arun(self, description: str, state: dict[str, Any] | None = None) -> str:
        task_description = description.strip()
        if not task_description:
            return "Subtask description is required."

        state = dict(state or {})
        messages: list[AnyMessage] = [
            SystemMessage(content=SUBTASK_SYSTEM_PROMPT),
            HumanMessage(content=task_description),
        ]

        last_text = ""
        for _ in range(self.max_turns):
            allowed_descriptors = self._select_descriptors(task_description, state)
            response = await self._call_model(
                messages,
                [descriptor.tool for descriptor in allowed_descriptors],
            )
            messages.append(response)
            response_text = message_text(response).strip()
            if response_text:
                last_text = response_text

            tool_calls = list(getattr(response, "tool_calls", []) or [])
            if not tool_calls:
                return response_text or last_text or "Subtask completed without a final summary."

            if not allowed_descriptors:
                return "Subtask requested tools, but no allowed subtask tools are enabled."

            tool_messages = await self._execute_tool_calls(
                response,
                state,
                [descriptor.tool for descriptor in allowed_descriptors],
            )
            messages.extend(tool_messages)

        if last_text:
            return (
                f"Subtask stopped after {self.max_turns} turns without final answer. "
                f"Last note: {last_text}"
            )
        return f"Subtask stopped after {self.max_turns} turns without final answer."

    def _select_descriptors(
        self,
        description: str,
        state: dict[str, Any],
    ) -> list[Any]:
        from app.runtime.model_factory import select_relevant_tools_for_messages

        all_tools = [descriptor.tool for descriptor in self.tool_descriptors]
        intent_tools = select_relevant_tools_for_messages(
            messages=[HumanMessage(content=description)],
            tools=all_tools,
        )
        return allowed_subtask_descriptors(
            self.tool_descriptors,
            state=state,
            intent_tools=intent_tools,
        )

    async def _call_model(
        self,
        messages: list[AnyMessage],
        tools: Sequence[BaseTool],
    ) -> AIMessage:
        model = self.model
        if model is None and self.settings is not None:
            model = build_model(self.settings.default_model, self.settings)
        if model is None:
            return AIMessage(
                content=(
                    "Subtask delegation is unavailable because no model settings "
                    "were provided."
                )
            )

        runnable = bind_tools(model, tools) if tools and hasattr(model, "bind_tools") else model
        if self.settings is not None:
            return await ainvoke_with_retry(runnable, messages, self.settings)
        return await runnable.ainvoke(messages)

    async def _execute_tool_calls(
        self,
        response: AIMessage,
        state: dict[str, Any],
        tools: Sequence[BaseTool],
    ) -> list[ToolMessage]:
        tool_node = ToolNode(
            list(tools),
            awrap_tool_call=(
                self.tool_hooks.awrap_tool_call if self.tool_hooks is not None else None
            ),
        )
        result = await tool_node.ainvoke({**state, "messages": [response]})
        messages = result.get("messages", []) if isinstance(result, dict) else result
        return [message for message in messages if isinstance(message, ToolMessage)]


def build_task_tool(executor: TaskExecutor) -> StructuredTool:
    async def task(
        description: str,
        state: Annotated[dict[str, Any], InjectedState],
        run_in_background: bool = False,
    ) -> str:
        """Launch a focused subtask; set run_in_background for long-running subtasks."""

        _ = run_in_background
        return await executor.arun(description, state)

    tool = StructuredTool.from_function(
        coroutine=task,
        name=TASK_TOOL_NAME,
        description=(
            "Launch a focused subtask with isolated context for complex research or "
            "inspection work. Set run_in_background=true for slow independent subtasks "
            "so the parent agent can continue while the result is delivered later. "
            "The subtask can only use enabled read-only tools and returns only its "
            "final summary."
        ),
    )
    setattr(tool, "_opendesign_task_executor", executor)
    return tool


def configure_task_tool_hooks(tool_registry: Any, tool_hooks: Any) -> None:
    for descriptor in getattr(tool_registry, "descriptors", []):
        executor = getattr(_descriptor_attr(descriptor, "tool"), "_opendesign_task_executor", None)
        if isinstance(executor, TaskExecutor):
            executor.tool_hooks = tool_hooks
