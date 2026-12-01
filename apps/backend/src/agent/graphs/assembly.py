from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

from deepagents.backends.protocol import BackendProtocol, SandboxBackendProtocol
from deepagents.middleware.filesystem import FilesystemMiddleware
from deepagents.middleware.summarization import create_summarization_middleware
from e2b import AsyncSandbox

from src.agent.graphs.backend import create_backend_param
from src.agent.runtime.context import create_context_schema_param
from src.agent.graphs.coverage import validate_assembled_params
from src.agent.graphs.memory import create_memory_param
from src.agent.middleware import create_middleware_param
from src.agent.middleware.user_input import UserInputMiddleware
from src.agent.tools.user_input import eligible_user_input_tool_names, request_user_input, request_user_input_async
from src.agent.middleware.context_tokens import ContextUsageMiddleware
from src.agent.middleware.tool_result_budget import limit_tool_output
from src.agent.models import create_model_param
from src.agent.models.environment import ModelEnvironment
from src.agent.graphs.permissions import create_permissions_param
from src.agent.graphs.skills import create_skills_param
from src.agent.graphs.skills.reload import RefreshingSkillsMiddleware
from src.agent.graphs.knowledge_subagent import knowledge_role
from src.agent.subagents.knowledge_researcher.dependencies import KnowledgeSafeSummarization
from src.agent.graphs.system_prompt import create_system_prompt_param
from src.agent.tools import create_tools_param
from src.agent.plugins.catalog import PluginToolCatalog
from src.agent.subagents.collaboration.tasks import TaskRepository
from src.agent.subagents.collaboration.tools import create_collaboration_tools, create_knowledge_task_tools
from src.agent.subagents.collaboration.mentions import RoleMentionMiddleware
from src.agent.runtime.run_context import EffectiveRunContext

if TYPE_CHECKING:
    from src.agent.plugins.admission.catalog import RunPluginCatalog

_APPROVED_FILESYSTEM_TOOLS = [
    "ls",
    "read_file",
    "write_file",
    "edit_file",
    "glob",
    "grep",
    "execute",
]


def assemble_agent_params(
    *,
    model_environment: ModelEnvironment,
    logger: logging.Logger,
    sandbox: AsyncSandbox | None = None,
    backend: SandboxBackendProtocol | None = None,
    workspace_execution: bool = False,
    workspace_scope: object | None = None,
    plugin_catalog: PluginToolCatalog | RunPluginCatalog | None = None,
    plugin_roles: tuple = (),
    skills_root: Path | None = None,
    skills_sources: tuple[str, ...] | None = None,
    attachment_backend: BackendProtocol | None = None,
    attachment_middleware: object | None = None,
    effective_run_context: EffectiveRunContext | None = None,
    collaboration_repository: TaskRepository | None = None,
    root_pause_repository: TaskRepository | None = None,
) -> dict[str, Any]:
    plugin_catalog = (
        plugin_catalog if plugin_catalog is not None else PluginToolCatalog()
    )
    plugin_roles = (knowledge_role(), *plugin_roles)
    task_tools = create_knowledge_task_tools(effective_run_context)
    roles = plugin_roles if collaboration_repository is not None else (plugin_roles[0],)
    if collaboration_repository is not None and effective_run_context is not None:
        task_tools += create_collaboration_tools(
            plugin_roles, plugin_catalog, effective_run_context, collaboration_repository,
        )
    tools = [*create_tools_param(), *plugin_catalog.tools, *task_tools]
    question_tools = eligible_user_input_tool_names(
        effective_run_context if workspace_scope is not None else None,
        can_steer=collaboration_repository is not None,
    )
    tools.extend(tool for tool in (request_user_input, request_user_input_async) if tool.name in question_tools)
    if backend is None:
        backend_param = (
            create_backend_param(
                skills_root=skills_root, attachment_backend=attachment_backend
            )
            if sandbox is None
            else create_backend_param(
                sandbox=sandbox,
                skills_root=skills_root,
                attachment_backend=attachment_backend,
            )
        )
    else:
        backend_param = create_backend_param(
            backend=backend,
            skills_root=skills_root,
            attachment_backend=attachment_backend,
        )
    model = create_model_param(model_environment=model_environment)
    params: dict[str, Any] = {
        "model": model,
        "tools": list(tools),
        "system_prompt": create_system_prompt_param(),
        "middleware": [
            RefreshingSkillsMiddleware(
                backend=backend_param,
                sources=skills_sources
                if skills_sources is not None
                else create_skills_param(),
            ),
            FilesystemMiddleware(
                backend=backend_param,
                tool_token_limit_before_evict=None,
                tools=_APPROVED_FILESYSTEM_TOOLS,
                permissions=create_permissions_param(
                    attachments=attachment_backend is not None
                ),
            ),
            *create_middleware_param(
                model_environment=model_environment,
                logger=logger,
                workspace_scope=workspace_scope,
                effective_run_context=effective_run_context,
                plugin_catalog=plugin_catalog,
                collaboration_repository=collaboration_repository,
                can_pause_root=root_pause_repository is not None,
            ),
            RoleMentionMiddleware(roles, effective_run_context),
            *([attachment_middleware] if attachment_middleware is not None else []),
        ],
        "subagents": [],
        "skills": list(skills_sources)
        if skills_sources is not None
        else create_skills_param(),
        "memory": create_memory_param(),
        "permissions": create_permissions_param(
            attachments=attachment_backend is not None
        ),
        "backend": backend_param,
        "context_schema": create_context_schema_param(),
    }
    if attachment_middleware is not None:
        # wrap_model_call runs in list order. Resolve the model and explicit
        # composer selections before hydrating IDs, then let the official
        # filesystem middleware scrub/offload using that same selected model.
        filesystem_middleware = params["middleware"].pop(1)
        params["middleware"].append(filesystem_middleware)
    params["middleware"].append(limit_tool_output)
    if workspace_scope is not None:
        params["middleware"].append(UserInputMiddleware(workspace_scope))
    params["middleware"].append(KnowledgeSafeSummarization(
        create_summarization_middleware(model, backend_param), runtime_backend=backend_param,
    ))
    params["middleware"].append(ContextUsageMiddleware(effective_run_context))
    validate_assembled_params(params)
    return params
