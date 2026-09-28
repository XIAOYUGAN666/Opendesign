from __future__ import annotations

import logging
import re
from collections.abc import Awaitable, Callable, Sequence

from langchain.agents.middleware import (
    AgentMiddleware,
    ModelRequest,
    ModelResponse,
    wrap_model_call,
    ModelCallLimitMiddleware,
    TodoListMiddleware,
    ToolCallLimitMiddleware,
)
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from app.agent.params.middleware.retry import (
    create_model_retry_middleware,
    create_tool_retry_middleware,
)
from app.agent.params.middleware.current_user_time import (
    create_current_user_time_middleware,
)
from app.agent.params.middleware.approval.factory import create_approval_middleware
from app.agent.params.middleware.knowledge_citations.middleware import (
    KnowledgeCitationsMiddleware,
)
from app.agent.params.middleware.runtime import (
    create_runtime_model_middleware,
    create_runtime_tool_selection_middleware,
)
from app.agent.params.model.environment import ModelEnvironment
from app.agent.plugin_runtime.catalog import PluginToolCatalog
from app.agent.plugin_runtime.composition import get_plugin_runtime_composition

_MAX_MODEL_CALLS_PER_RUN = 24
_MAX_SUBAGENT_DELEGATIONS_PER_RUN = 1


def _parse_composer_references(text: str) -> list[tuple[str, str]]:
    # assistant-ui default formatter/backend example. This is not a Markdown
    # parser: code, quotes and text attachment provenance are not isolated.
    return list(dict.fromkeys(
        (kind, name or label)
        for kind, label, name in re.findall(
            r":([\w-]+)\[([^\]]+)\](?:\{name=([^}]+)\})?", text, flags=re.ASCII
        )
        if kind in {"skill", "plugin"}
    ))


def _composer_task_texts(messages: Sequence[BaseMessage]) -> tuple[str, ...]:
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            if isinstance(message.content, str):
                return (message.content,)
            return tuple(
                part["text"] for part in message.content
                if isinstance(part, dict) and part.get("type") == "text"
                and isinstance(part.get("text"), str)
            )
    return ()


def create_composer_reference_middleware(*, plugin_catalog: PluginToolCatalog) -> AgentMiddleware:
    @wrap_model_call
    async def composer_references(
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        references = list(dict.fromkeys(
            reference for text in _composer_task_texts(request.messages)
            for reference in _parse_composer_references(text)
        ))
        if not references:
            return await handler(request)
        skills = {}
        for skill in request.state.get("skills_metadata", []) or []:
            match = re.fullmatch(r"/skills/([a-z][a-z0-9-]{0,63})/SKILL\.md", skill["path"])
            if match:
                skills[match[1]] = skill
        descriptors = (
            await get_plugin_runtime_composition().registry.eligible()
            if any(kind == "plugin" for kind, _ in references) else ()
        )
        available_tools = {
            tool.get("name") if isinstance(tool, dict) else tool.name
            for tool in request.tools
        }
        lines = ["Composer selections for the current user task:"]
        for kind, identifier in references:
            if kind == "skill":
                skill = skills.get(identifier)
                if skill is None:
                    raise ValueError("所选技能当前不可用，请重新选择已启用的技能后发送。")
                lines.append(f"- Explicitly selected skill: {skill['name']}. Read {skill['path']} with read_file and follow its instructions for this task.")
            else:
                tools = [
                    entry.adapter_tool_name
                    for descriptor in descriptors if descriptor.packageId == identifier
                    for entry in plugin_catalog.tools_by_adapter_name.values()
                    if entry.connector_instance_id == descriptor.connectorInstanceId
                    and entry.generation == descriptor.generation
                    and entry.approval_preference != "block"
                    and entry.adapter_tool_name in available_tools
                ]
                if not tools:
                    raise ValueError("所选插件当前不可用，请检查连接与工具权限并重新选择后发送。")
                lines.append(f"- Prefer the selected plugin {identifier} for relevant work, using its available tools: {', '.join(tools)}.")
        lines.append("Other authorized capabilities remain available. Follow existing permissions and approval requirements.")
        system_message = request.system_message or SystemMessage(content=[])
        return await handler(request.override(system_message=SystemMessage(content=[
            *system_message.content_blocks,
            {"type": "text", "text": "\n".join(lines)},
        ])))

    return composer_references


def create_middleware_param(
    *,
    model_environment: ModelEnvironment,
    logger: logging.Logger,
    plugin_catalog: PluginToolCatalog | None = None,
    workspace_scope: object | None = None,
) -> list:
    approval = create_approval_middleware(
        registry_service=plugin_catalog,
        model_environment=model_environment,
        logger=logger,
        workspace_scope=workspace_scope,
    )
    middleware = [
        TodoListMiddleware(),
        create_runtime_tool_selection_middleware(),
        # A task tool invokes a Deep Agents subagent. One delegation is enough for
        # the current single-researcher setup; additional attempts return a
        # ToolMessage so the parent can produce a response instead of looping.
        ToolCallLimitMiddleware(
            tool_name="task",
            run_limit=_MAX_SUBAGENT_DELEGATIONS_PER_RUN,
            exit_behavior="continue",
        ),
        create_tool_retry_middleware(),
        approval,
        KnowledgeCitationsMiddleware(),
        create_runtime_model_middleware(model_environment, logger),
        create_model_retry_middleware(),
        # Final circuit breaker: ending emits an AI message and lets the LangGraph
        # stream complete when provider failures would otherwise cause a loop.
        ModelCallLimitMiddleware(
            run_limit=_MAX_MODEL_CALLS_PER_RUN,
            exit_behavior="end",
        ),
        create_current_user_time_middleware(),
        create_composer_reference_middleware(plugin_catalog=plugin_catalog or PluginToolCatalog()),
    ]
    return middleware
