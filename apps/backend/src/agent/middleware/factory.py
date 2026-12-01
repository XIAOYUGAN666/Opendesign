from __future__ import annotations

import logging
import re
from collections.abc import Awaitable, Callable, Sequence
from typing import TYPE_CHECKING

from langchain.agents.middleware import (
    AgentMiddleware,
    ModelCallLimitMiddleware,
    ModelRequest,
    ModelResponse,
    TodoListMiddleware,
    wrap_model_call,
)
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from src.agent.approvals.factory import create_approval_middleware
from src.agent.middleware.current_user_time import (
    create_current_user_time_middleware,
)
from src.agent.middleware.retry import (
    create_model_retry_middleware,
    create_tool_retry_middleware,
)
from src.agent.middleware.run_activity import RunActivityMiddleware
from src.agent.middleware.file_change import FileChangeMiddleware
from src.agent.middleware.tool_media import ToolMediaMiddleware
from src.agent.middleware.runtime import (
    create_runtime_model_middleware,
    create_runtime_tool_selection_middleware,
)
from src.agent.middleware.runtime.model import project_mcp_tool_schemas
from src.agent.models.environment import ModelEnvironment
from src.agent.subagents.knowledge_researcher.visuals import KnowledgeVisualDeliveryMiddleware
from src.agent.plugins.catalog import PluginToolCatalog
from src.agent.subagents.collaboration.mentions import WaitForKnowledgeTasks
from src.agent.runtime.run_context import EffectiveRunContext

if TYPE_CHECKING:
    from src.agent.plugins.admission.catalog import RunPluginCatalog

_MAX_MODEL_CALLS_PER_RUN = 24


def _parse_composer_references(text: str) -> list[tuple[str, str]]:
    # assistant-ui default formatter/backend example. This is not a Markdown
    # parser: code, quotes and text attachment provenance are not isolated.
    return list(
        dict.fromkeys(
            (kind, name or label)
            for kind, label, name in re.findall(
                r":([\w-]+)\[([^\]]+)\](?:\{name=([^}]+)\})?", text, flags=re.ASCII
            )
            if kind in {"skill", "plugin"}
        )
    )


def _composer_task_texts(messages: Sequence[BaseMessage]) -> tuple[str, ...]:
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            if isinstance(message.content, str):
                return (message.content,)
            return tuple(
                part["text"]
                for part in message.content
                if isinstance(part, dict)
                and part.get("type") == "text"
                and isinstance(part.get("text"), str)
            )
    return ()


def create_composer_reference_middleware(
    *, plugin_catalog: PluginToolCatalog | RunPluginCatalog
) -> AgentMiddleware:
    @wrap_model_call
    async def composer_references(
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        references = list(
            dict.fromkeys(
                reference
                for text in _composer_task_texts(request.messages)
                for reference in _parse_composer_references(text)
            )
        )
        if not references:
            return await handler(request)
        skills = {}
        for skill in request.state.get("skills_metadata", []) or []:
            match = re.fullmatch(
                r"/skills/(?:\.plugin-sources/((?:plugin|package)-[0-9a-f]{16})/)?([a-z][a-z0-9-]{0,63})/SKILL\.md",
                skill["path"],
            )
            if match:
                identifier = f"{match[1]}--{match[2]}" if match[1] else match[2]
                # A trusted ID must designate exactly one actual metadata path.
                # Never resolve a missing ID by native/display name.
                skills[identifier] = None if identifier in skills else skill
        available_tools = {
            tool.get("name") if isinstance(tool, dict) else tool.name
            for tool in request.tools
        }
        lines = ["Composer selections for the current user task:"]
        for plugin, server in getattr(plugin_catalog, "unavailable_servers", ()):
            lines.append(f"- The selected plugin {plugin} has an unavailable MCP server: {server}. Continue with available capabilities and explain the limitation in the response when relevant.")
        for kind, identifier in references:
            if kind == "skill":
                skill = skills.get(identifier)
                if skill is None:
                    raise ValueError(
                        "所选技能当前不可用，请重新选择已启用的技能后发送。"
                    )
                lines.append(
                    f"- Explicitly selected skill: {skill['name']}. Read {skill['path']} with read_file and follow its instructions for this task."
                )
            else:
                tools = {
                    entry.adapter_tool_name
                    for entry in plugin_catalog.tools_by_adapter_name.values()
                    if (getattr(entry, "package_id", None) or getattr(
                        getattr(entry, "plugin_identity", None), "packageId", None
                    ))
                    == identifier
                    and entry.approval_preference != "block"
                    and entry.adapter_tool_name in available_tools
                }
                tools.update(
                    tool.name for tool in request.tools if not isinstance(tool, dict)
                    and (tool.metadata or {}).get("plugin_package_id") == identifier
                )
                if not tools:
                    lines.append(f"- The selected plugin {identifier} has no available tools. Continue with the available capabilities and mention the limitation if relevant.")
                    continue
                lines.append(
                    f"- Prefer the selected plugin {identifier} for relevant work, using its available tools: {', '.join(sorted(tools))}."
                )
        lines.append(
            "Other authorized capabilities remain available. Follow existing permissions and approval requirements."
        )
        system_message = request.system_message or SystemMessage(content=[])
        return await handler(
            request.override(
                system_message=SystemMessage(
                    content=[
                        *system_message.content_blocks,
                        {"type": "text", "text": "\n".join(lines)},
                    ]
                )
            )
        )

    return composer_references


def create_middleware_param(
    *,
    model_environment: ModelEnvironment,
    logger: logging.Logger,
    plugin_catalog: PluginToolCatalog | RunPluginCatalog | None = None,
    workspace_scope: object | None = None,
    effective_run_context: EffectiveRunContext | None = None,
    collaboration_repository=None,
    can_pause_root: bool = False,
) -> list:
    approval = create_approval_middleware(
        registry_service=plugin_catalog,
        model_environment=model_environment,
        logger=logger,
        workspace_scope=workspace_scope,
        collaboration=collaboration_repository,
    )
    middleware = [
        RunActivityMiddleware(
            effective_run_context=effective_run_context, plugin_catalog=plugin_catalog,
            collaboration_repository=collaboration_repository,
            can_pause_root=can_pause_root,
        ),
        TodoListMiddleware(),
        create_runtime_tool_selection_middleware(effective_run_context),
        create_tool_retry_middleware(),
        FileChangeMiddleware(),
        approval,
        create_runtime_model_middleware(model_environment, logger),
        ToolMediaMiddleware(model_environment),
        WaitForKnowledgeTasks(),
        KnowledgeVisualDeliveryMiddleware(effective_run_context),
        create_model_retry_middleware(),
        # Final circuit breaker: ending emits an AI message and lets the LangGraph
        # stream complete when provider failures would otherwise cause a loop.
        ModelCallLimitMiddleware(
            run_limit=_MAX_MODEL_CALLS_PER_RUN,
            exit_behavior="end",
        ),
        create_current_user_time_middleware(),
        create_composer_reference_middleware(
            plugin_catalog=plugin_catalog or PluginToolCatalog()
        ),
        project_mcp_tool_schemas,
    ]
    if collaboration_repository is not None and effective_run_context is not None:
        from src.agent.middleware.runtime.model import CollaborationSamplingMiddleware
        from src.agent.subagents.collaboration.tasks import TurnKey

        turn = TurnKey(effective_run_context.thread_id, effective_run_context.logical_run_id)
        middleware.append(CollaborationSamplingMiddleware(
            collaboration_repository, turn, pausable=can_pause_root,
        ))
    return middleware
