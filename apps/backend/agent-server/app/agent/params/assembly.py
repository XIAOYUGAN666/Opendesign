from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

from deepagents.backends.protocol import BackendProtocol, SandboxBackendProtocol
from deepagents.middleware.filesystem import FilesystemMiddleware
from deepagents.middleware.summarization import create_summarization_middleware
from e2b import AsyncSandbox

from app.agent.params.backend import create_backend_param
from app.agent.params.context_schema import create_context_schema_param
from app.agent.params.coverage import validate_assembled_params
from app.agent.params.memory import create_memory_param
from app.agent.params.middleware import create_middleware_param
from app.agent.params.middleware.context_tokens import ContextUsageMiddleware
from app.agent.params.middleware.tool_result_budget import create_tool_result_budget_middleware
from app.agent.params.model import create_model_param
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.permissions import create_permissions_param
from app.agent.params.skills import create_skills_param
from app.agent.params.skills.reload import RefreshingSkillsMiddleware
from app.agent.params.subagents import create_subagents_param
from app.agent.params.subagents.knowledge_researcher.dependencies import KnowledgeSafeSummarization
from app.agent.params.system_prompt import create_system_prompt_param
from app.agent.params.tools import create_tools_param
from app.agent.params.tools.result_read import create_result_reader
from app.agent.plugin_runtime.catalog import PluginToolCatalog
from app.agent.run_context import EffectiveRunContext

if TYPE_CHECKING:
    from app.agent.plugin_runtime.admission.catalog import RunPluginCatalog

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
    skills_root: Path | None = None,
    skills_sources: tuple[str, ...] | None = None,
    attachment_backend: BackendProtocol | None = None,
    attachment_middleware: object | None = None,
    effective_run_context: EffectiveRunContext | None = None,
) -> dict[str, Any]:
    plugin_catalog = (
        plugin_catalog if plugin_catalog is not None else PluginToolCatalog()
    )
    tools = create_tools_param()
    tools = [*tools, *plugin_catalog.tools]
    subagents = create_subagents_param(
        plugin_catalog=plugin_catalog,
        model_environment=model_environment,
        effective_run_context=effective_run_context,
        workspace_scope=workspace_scope,
        logger=logger,
        skills_sources=skills_sources
        if skills_sources is not None
        else create_skills_param(),
    )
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
        "tools": [*tools, create_result_reader(backend_param)],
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
                _permissions=create_permissions_param(
                    attachments=attachment_backend is not None
                ),
            ),
            *create_middleware_param(
                model_environment=model_environment,
                logger=logger,
                workspace_scope=workspace_scope,
                effective_run_context=effective_run_context,
                plugin_catalog=plugin_catalog,
            ),
            *([attachment_middleware] if attachment_middleware is not None else []),
        ],
        "subagents": subagents,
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
    params["middleware"].append(create_tool_result_budget_middleware(backend_param))
    params["middleware"].append(KnowledgeSafeSummarization(
        create_summarization_middleware(model, backend_param), runtime_backend=backend_param,
    ))
    params["middleware"].append(ContextUsageMiddleware(effective_run_context))
    validate_assembled_params(params)
    return params
