from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from deepagents import create_deep_agent
from e2b import AsyncSandbox
from deepagents.backends.protocol import BackendProtocol, SandboxBackendProtocol

from src.agent.graphs import assemble_agent_params
from src.agent.workspace.middleware import create_workspace_session_middleware
from src.agent.models import ModelEnvironment, load_model_environment
from src.agent.runtime.run_context import EffectiveRunContext
from src.agent.runtime.run_config import normalize_run_config
from src.agent.plugins.catalog import PluginToolCatalog
from src.agent.middleware.runtime.model import RootPauseMiddleware
from src.agent.subagents.collaboration.tasks import TaskRepository, TurnKey


def build_agent_graph(
    *,
    sandbox: AsyncSandbox | None = None,
    backend: SandboxBackendProtocol | None = None,
    workspace_session: object | None = None,
    effective_run_context: EffectiveRunContext | None = None,
    model_environment: ModelEnvironment | None = None,
    logger: logging.Logger | None = None,
    plugin_catalog: PluginToolCatalog | None = None,
    plugin_roles: tuple = (),
    collaboration_repository=None,
    root_pause_repository: TaskRepository | None = None,
    skills_root: Path | None = None,
    skills_sources: tuple[str, ...] | None = None,
    attachment_backend: BackendProtocol | None = None,
    attachment_middleware: object | None = None,
) -> Any:
    """Assemble one graph; it owns no process-global Workspace session cache."""

    environment = model_environment or load_model_environment()
    active_logger = logger or logging.getLogger("agent")
    params = assemble_agent_params(
        model_environment=environment,
        logger=active_logger,
        sandbox=sandbox,
        backend=backend,
        workspace_execution=workspace_session is not None,
        workspace_scope=workspace_session,
        effective_run_context=effective_run_context,
        plugin_catalog=plugin_catalog,
        plugin_roles=plugin_roles,
        collaboration_repository=collaboration_repository,
        root_pause_repository=root_pause_repository,
        skills_root=skills_root,
        skills_sources=skills_sources,
        attachment_backend=attachment_backend,
        attachment_middleware=attachment_middleware,
    )
    if root_pause_repository is not None and effective_run_context is not None:
        params["middleware"].insert(0, RootPauseMiddleware(
            root_pause_repository,
            TurnKey(effective_run_context.thread_id, effective_run_context.logical_run_id),
        ))
    if workspace_session is not None:
        params["middleware"] = [
            *params["middleware"],
            create_workspace_session_middleware(workspace_session, effective_run_context),
        ]
    return create_deep_agent(**params).with_config(normalize_run_config(None))
