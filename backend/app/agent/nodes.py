from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.runtime import Runtime

from app.agent.context import (
    compact_messages_for_model,
    context_policy_from_settings,
    is_context_length_error,
    reactive_compact_messages,
)
from app.agent.prompting import (
    TODO_REMINDER_THRESHOLD as PROMPT_TODO_REMINDER_THRESHOLD,
)
from app.agent.prompting import (
    PromptAssemblyContext,
    assemble_system_prompt,
)
from app.agent.runtime.background_tasks import BackgroundTaskManager
from app.agent.runtime.memory import load_long_term_memory, save_long_term_memory
from app.agent.runtime.modeling import (
    ModelCandidate,
    ainvoke_with_retry,
    bind_tools,
    build_model,
    candidate_model_route,
)
from app.agent.runtime.recovery import (
    CONTINUATION_PROMPT,
    ESCALATED_MAX_TOKENS,
    MAX_OUTPUT_TOKEN_RECOVERY_ATTEMPTS,
    is_output_token_limit_response,
    merge_output_token_responses,
)
from app.agent.runtime.task_system import AgentTaskStore
from app.agent.runtime.team import AgentTeamManager
from app.agent.state import AgentState
from app.agent.tools.capabilities import select_tools_for_state
from app.agent.tools.skills import skill_catalog_from_tools
from app.agent.tools.todos import TODO_WRITE_TOOL_NAME
from app.attachments.content_blocks import project_latest_human_with_attachments
from app.runtime.config import AppSettings
from app.runtime.model_factory import select_relevant_tools_for_messages

TODO_REMINDER_THRESHOLD = PROMPT_TODO_REMINDER_THRESHOLD


def _model_provider_parts(model_id: str) -> tuple[str | None, str]:
    provider, separator, model_name = model_id.partition(":")
    if not separator:
        return None, model_id
    return provider.strip() or None, model_name.strip()


def _model_trace_entry(
    candidate: ModelCandidate,
    status: str,
    error: Exception | None = None,
) -> dict[str, Any]:
    provider, model_name = _model_provider_parts(candidate.model_id)
    entry = {
        "id": candidate.model_id,
        "provider": provider,
        "model": model_name,
        "reason": candidate.reason,
        "status": status,
    }
    if error is not None:
        entry["error"] = str(error)
    return entry


def _runtime_thread_id(runtime: Runtime[Any] | Any) -> str | None:
    config = getattr(runtime, "config", None)
    value: Any = None
    if isinstance(config, dict):
        configurable = config.get("configurable") or {}
        metadata = config.get("metadata") or {}
        value = configurable.get("thread_id") or metadata.get("thread_id")
    if value is None:
        execution_info = getattr(runtime, "execution_info", None)
        value = getattr(execution_info, "thread_id", None)
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def build_background_notifications_node(
    manager: BackgroundTaskManager,
):
    def collect_background_notifications(
        state: AgentState,
        runtime: Runtime[Any],
    ) -> dict[str, Any]:
        thread_id = _runtime_thread_id(runtime)
        notifications = manager.collect_notifications(thread_id=thread_id)
        return {
            "messages": [],
            "background_notifications": notifications,
            "background_tasks": manager.snapshot(thread_id=thread_id),
        }

    return collect_background_notifications


def build_team_notifications_node(
    manager: AgentTeamManager,
):
    def collect_team_notifications(
        state: AgentState,
        runtime: Runtime[Any],
    ) -> dict[str, Any]:
        _ = state
        thread_id = _runtime_thread_id(runtime)
        if thread_id is None:
            return {
                "messages": [],
                "team_notifications": [],
                "team_members": [],
                "team_messages": [],
                "team_protocols": [],
            }
        notifications = manager.collect_notifications(thread_id=thread_id)
        snapshot = manager.snapshot(thread_id=thread_id)
        return {
            "messages": [],
            "team_thread_id": thread_id,
            "team_notifications": notifications,
            "team_members": snapshot["members"],
            "team_messages": snapshot["messages"],
            "team_protocols": snapshot["protocols"],
        }

    return collect_team_notifications


def build_task_snapshot_node(
    store: AgentTaskStore,
):
    def collect_task_snapshot(
        state: AgentState,
        runtime: Runtime[Any],
    ) -> dict[str, Any]:
        _ = state
        _ = runtime
        return {
            "messages": [],
            "agent_tasks": [task.to_dict() for task in store.list_tasks()],
        }

    return collect_task_snapshot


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
    enabled_tool_names: Sequence[str] = (),
) -> list[SystemMessage]:
    result = assemble_system_prompt(
        PromptAssemblyContext(
            state=state,
            memory_context=memory_context,
            skill_catalog=skill_catalog,
            enabled_tool_names=enabled_tool_names,
        )
    )
    return result.messages


def build_call_model_node(
    tools: Sequence[BaseTool],
    settings: AppSettings,
    mcp_tool_provider: Any | None = None,
):
    all_tools = list(tools)
    skill_catalog = skill_catalog_from_tools(tuple(all_tools))
    context_policy = context_policy_from_settings(settings)

    async def candidate_tools_for_state(state: AgentState) -> list[BaseTool]:
        candidate_tools = list(all_tools)
        if mcp_tool_provider is not None:
            try:
                candidate_tools.extend(await mcp_tool_provider.tools_for_state(dict(state)))
            except Exception:
                candidate_tools = list(all_tools)

        by_name: dict[str, BaseTool] = {}
        for tool in candidate_tools:
            name = str(getattr(tool, "name", "") or "")
            if name and name not in by_name:
                by_name[name] = tool
        return list(by_name.values())

    async def call_model(
        state: AgentState,
        runtime: Runtime[Any],
    ) -> dict[str, Any]:
        state_messages = state.get("messages", [])
        compacted_state_messages = compact_messages_for_model(
            list(state_messages),
            context_policy,
        )
        attachment_projection = project_latest_human_with_attachments(
            compacted_state_messages,
            pending_attachments=list(state.get("pending_attachments", []) or []),
            pending_attachment_reads=list(
                state.get("pending_attachment_reads", []) or []
            ),
            storage_root=getattr(
                settings,
                "attachment_storage_root",
                ".langgraph_api/attachments",
            ),
        )
        compacted_state_messages = attachment_projection.messages
        todo_rounds_since_update = next_todo_round_count(state)
        candidate_tools = await candidate_tools_for_state(state)

        web_tools = select_relevant_tools_for_messages(
            messages=state_messages,
            tools=candidate_tools,
        )
        relevant_tools = select_tools_for_state(
            state=dict(state),
            tools=candidate_tools,
            web_tools=web_tools,
        )
        memory_context = await load_long_term_memory(runtime, messages=state_messages)
        state_for_prompt = dict(state)
        state_for_prompt["todo_rounds_since_update"] = todo_rounds_since_update

        def build_model_input(
            messages: list[Any],
            *,
            recovery_messages: Sequence[Any] = (),
        ) -> list[Any]:
            next_input = build_system_messages(
                state_for_prompt,
                memory_context=memory_context,
                skill_catalog=skill_catalog,
                enabled_tool_names=tuple(tool.name for tool in relevant_tools),
            )
            next_input.extend(messages)
            next_input.extend(recovery_messages)
            return next_input

        model_input = build_model_input(compacted_state_messages)

        last_error: Exception | None = None
        reactive_compactions = 0
        route = candidate_model_route(
            compacted_state_messages,
            settings,
            state.get("model_selection"),
        )
        model_trace: list[dict[str, Any]] = []
        for candidate in route.candidates:
            model_name = candidate.model_id
            output_token_limit: int | None = None
            has_escalated_output_tokens = False
            output_token_recoveries = 0
            output_token_partials: list[AIMessage] = []
            recovery_messages: list[Any] = []
            while True:
                try:
                    runnable = bind_tools(
                        build_model(
                            model_name,
                            settings,
                            output_token_limit=output_token_limit,
                        ),
                        relevant_tools,
                    )
                    response = await ainvoke_with_retry(runnable, model_input, settings)
                    if is_output_token_limit_response(response):
                        if not has_escalated_output_tokens:
                            output_token_limit = ESCALATED_MAX_TOKENS
                            has_escalated_output_tokens = True
                            continue
                        if output_token_recoveries < MAX_OUTPUT_TOKEN_RECOVERY_ATTEMPTS:
                            output_token_partials.append(response)
                            output_token_recoveries += 1
                            recovery_messages = [
                                *output_token_partials,
                                HumanMessage(content=CONTINUATION_PROMPT),
                            ]
                            model_input = build_model_input(
                                compacted_state_messages,
                                recovery_messages=recovery_messages,
                            )
                            continue
                        response = merge_output_token_responses(
                            output_token_partials,
                            response,
                        )
                    else:
                        response = merge_output_token_responses(
                            output_token_partials,
                            response,
                        )
                    await save_long_term_memory(
                        runtime,
                        messages=state_messages,
                        response=response,
                    )
                    success_entry = _model_trace_entry(candidate, "success")
                    model_trace.append(success_entry)
                    provider, model_name_only = _model_provider_parts(candidate.model_id)
                    result = {
                        "messages": [response],
                        "todo_rounds_since_update": todo_rounds_since_update,
                        "model_selection": route.selection,
                        "selected_model": {
                            "id": candidate.model_id,
                            "provider": provider,
                            "model": model_name_only,
                            "reason": candidate.reason,
                        },
                        "model_trace": model_trace,
                    }
                    if attachment_projection.projected:
                        result["pending_attachments"] = []
                        result["pending_attachment_reads"] = []
                    return result
                except Exception as exc:  # noqa: BLE001 - try configured fallback models.
                    if (
                        is_context_length_error(exc)
                        and reactive_compactions < context_policy.max_reactive_compactions
                    ):
                        compacted_state_messages = reactive_compact_messages(
                            compacted_state_messages,
                            context_policy,
                        )
                        model_input = build_model_input(
                            compacted_state_messages,
                            recovery_messages=recovery_messages,
                        )
                        reactive_compactions += 1
                        continue
                    last_error = exc
                    model_trace.append(_model_trace_entry(candidate, "error", exc))
                    break

        if last_error is None:
            raise RuntimeError("没有可用模型")
        raise last_error

    return call_model
