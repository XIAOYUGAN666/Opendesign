from __future__ import annotations

import logging
from typing import Any

from e2b import AsyncSandbox
from deepagents.middleware.filesystem import FilesystemMiddleware
from deepagents.backends.protocol import SandboxBackendProtocol
from app.agent.plugin_runtime.catalog import PluginToolCatalog
from app.agent.params.backend import create_backend_param
from app.agent.params.context_schema import create_context_schema_param
from app.agent.params.coverage import validate_assembled_params
from app.agent.params.memory import create_memory_param
from app.agent.params.middleware import create_middleware_param
from app.agent.params.model import create_model_param
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.permissions import create_permissions_param
from app.agent.params.skills import create_skills_param
from app.agent.params.skills.reload import RefreshingSkillsMiddleware
from pathlib import Path
from app.agent.params.subagents import create_subagents_param
from app.agent.params.system_prompt import create_system_prompt_param
from app.agent.params.tools import create_tools_param

_APPROVED_FILESYSTEM_TOOLS = [
    "ls", "read_file", "write_file", "edit_file", "glob", "grep", "execute"
]


def assemble_agent_params(
    *,
    model_environment: ModelEnvironment,
    logger: logging.Logger,
    sandbox: AsyncSandbox | None = None,
    backend: SandboxBackendProtocol | None = None,
    project_execution: bool = False,
    project_scope: object | None = None,
    plugin_catalog: PluginToolCatalog | None = None,
    skills_root: Path | None = None,
) -> dict[str, Any]:
    plugin_catalog = plugin_catalog if plugin_catalog is not None else PluginToolCatalog()
    tools = [] if project_execution else create_tools_param()
    tools = [*tools, *plugin_catalog.tools]
    subagents = create_subagents_param(model_environment=model_environment)
    if backend is None:
        backend_param = (
            create_backend_param(skills_root=skills_root)
            if sandbox is None
            else create_backend_param(sandbox=sandbox, skills_root=skills_root)
        )
    else:
        backend_param = create_backend_param(backend=backend, skills_root=skills_root)
    params: dict[str, Any] = {
        "model": create_model_param(model_environment=model_environment),
        "tools": tools,
        "system_prompt": create_system_prompt_param(),
        "middleware": [RefreshingSkillsMiddleware(backend=backend_param, sources=create_skills_param()), FilesystemMiddleware(
            backend=backend_param,
            tools=_APPROVED_FILESYSTEM_TOOLS,
            _permissions=create_permissions_param(),
        ), *create_middleware_param(
            model_environment=model_environment,
            logger=logger,
            project_scope=project_scope,
            plugin_catalog=plugin_catalog,
        )],
        "subagents": subagents,
        "skills": create_skills_param(),
        "memory": create_memory_param(),
        "permissions": create_permissions_param(),
        "backend": backend_param,
        "context_schema": create_context_schema_param(),
    }
    validate_assembled_params(params)
    return params
